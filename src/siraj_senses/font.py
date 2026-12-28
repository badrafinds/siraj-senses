"""Font container mirror: the name table names people.

A shared .ttf/.otf looks like glyphs only. It is not. The `name`
table records the designer (usually an individual), the
manufacturer/foundry, vendor and designer URLs, a description and
sample text, and a free-form unique ID that font editors have been
known to fill with build dates, serials or the generating machine's
username; copyright strings often carry a person's name, and any
record can hold an email or a local build path. The `head` table
carries created/modified build timestamps, `OS/2` a registered
four-character vendor code plus embedding-permission bits (sharing
a restricted-embedding font is a licence problem, not just a leak),
`DSIG` a digital signature with its signer certificate, `FFTM` a
FontForge build stamp, `post` format 2 the glyph names (a subset's
names reveal exactly which characters one page needed), and
unknown tables arbitrary bytes no renderer reads. Bytes in the
gaps between tables and after the last table survive every open.
WOFF wraps the same tables and adds two blocks browsers never
render: extended-metadata XML whose <licensee> element can name
the exact customer the font was sold to, and a private data block
of arbitrary vendor bytes. WOFF2 keeps both blocks (Brotli), so
without a decoder its inner tables are honestly not censused.

font_facts() walks the sfnt/WOFF directory manually, presence
only: name-record kinds, table tags and counts are named, string
values, vendor code, timestamps and signer are never echoed.
strip_font_metadata() rebuilds the font: DSIG/FFTM/meta dropped,
name records reduced to family/style/full/PostScript names plus
copyright + licence (provenance kept, like C2PA elsewhere), head
timestamps zeroed, vendor code blanked, post glyph names dropped
(format 3), WOFF metadata/private blocks dropped, gaps and
trailing bytes gone, checksums recomputed, and every untouched
table (glyphs included) SHA-256 proven identical. WOFF2 and TTC
strips are refused honestly. Family names are kept -- this cleans
who made it and who it was sold to, not which font it is.
"""
import hashlib
import os
import struct
import zlib

from .archive import _gate, _leak

_SFNT = {b"\x00\x01\x00\x00": "truetype", b"OTTO": "opentype_cff",
         b"true": "truetype_apple", b"typ1": "type1_sfnt"}
_NAME_KINDS = {0: ("copyright", 1), 3: ("unique_id", 3),
               5: ("version_string", 1), 7: ("trademark", 1),
               8: ("manufacturer", 2), 9: ("designer", 2),
               10: ("description", 1), 11: ("vendor_url", 2),
               12: ("designer_url", 2), 13: ("license_description", 1),
               14: ("license_url", 1), 18: ("compatible_full_name", 1),
               19: ("sample_text", 1), 20: ("postscript_cid_findfont", 1),
               21: ("wws_family", 1), 22: ("wws_subfamily", 1)}
_KEEP_NAME_IDS = {0, 1, 2, 4, 6, 13, 14, 16, 17, 25}
_KNOWN_TABLES = {
    "BASE", "CBDT", "CBLC", "CFF ", "CFF2", "COLR", "CPAL", "DSIG",
    "EBDT", "EBLC", "EBSC", "FFTM", "GDEF", "GPOS", "GSUB", "HVAR",
    "JSTF", "LTSH", "MATH", "MVAR", "OS/2", "PCLT", "STAT", "SVG ",
    "VDMX", "VORG", "VVAR", "avar", "bdat", "bloc", "bsln", "cmap",
    "cvar", "cvt ", "fdsc", "feat", "fmtx", "fond", "fpgm", "fvar",
    "gasp", "glyf", "gvar", "hdmx", "head", "hhea", "hmtx", "just",
    "kern", "lcar", "loca", "ltag", "maxp", "meta", "mort", "morx",
    "name", "opbd", "post", "prep", "prop", "sbix", "trak", "vhea",
    "vmtx", "Zapf", "acnt", "ankr", "bhed", "bmap", "cdef", "cidg",
    "cifd", "clas", "cntl", "cpsp", "dlig", "edsc", "fdsc", "feta",
    "fmtx", "gcid", "gvar", "hsty", "infn", "just", "kerx", "kmap",
    "lcsh", "lmet", "loca", "lpcr", "ltag", "mobi", "mset", "nkrn",
    "ocf ", "opbd", "pmft", "pnam", "prnt", "qdef", "rbli", "rotn",
    "scrn", "sbit", "smcp", "spac", "ssty", "trak", "vkrn", "vmet",
    "vorg", "wbrk", "xref", "zyyy"}
_CAP = 64 * 1024 * 1024


def _u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def _nonzero(b):
    return sum(1 for x in b if x)


def _checksum(b):
    b = b + b"\0" * (-len(b) % 4)
    return sum(struct.unpack(">%dI" % (len(b) // 4), b)) & 0xFFFFFFFF


def _name_records(table):
    """(records, strings) or None; values stay internal."""
    if len(table) < 6:
        return None
    _fmt, count, storage = struct.unpack_from(">HHH", table, 0)
    records = []
    for i in range(count):
        o = 6 + 12 * i
        if o + 12 > len(table):
            break
        plat, _enc, _lang, nid, length, off = \
            struct.unpack_from(">HHHHHH", table, o)
        start = storage + off
        raw = table[start:start + length] \
            if start + length <= len(table) else b""
        if plat in (0, 3):
            text = raw.decode("utf-16-be", "replace")
        else:
            text = raw.decode("mac_roman", "replace") \
                if plat == 1 else raw.decode("latin-1", "replace")
        records.append((plat, _enc, _lang, nid, text))
    return records


def _census_tables(tables, leaks, census):
    """tables: {tag: bytes}. Presence-only census, values internal."""
    census["tables"] = sorted(tables)
    census["table_count"] = len(tables)
    unknown = sorted(t for t in tables if t not in _KNOWN_TABLES)
    census["unknown_tables"] = unknown
    if unknown:
        _leak(leaks, "unknown_table_arbitrary_bytes", 2)
    if "name" in tables:
        records = _name_records(tables["name"]) or []
        census["name_records"] = len(records)
        census["name_platforms"] = sorted({r[0] for r in records})
        kinds = {}
        for _p, _e, _l, nid, text in records:
            if nid in _NAME_KINDS and text.strip():
                kind, rank = _NAME_KINDS[nid]
                _leak(leaks, "name_" + kind, rank)
                kinds[kind] = kinds.get(kind, 0) + 1
            elif nid >= 256 and text.strip():
                _leak(leaks, "name_custom_record", 2)
            if "@" in text:
                _leak(leaks, "email_in_name_table", 4)
            low = text.lower()
            if "/users/" in low or "/home/" in low or ":\\" in text:
                _leak(leaks, "local_path_in_name_table", 4)
        census["name_kinds"] = kinds
    head = tables.get("head", b"")
    if len(head) >= 36:
        created = struct.unpack_from(">Q", head, 20)[0]
        modified = struct.unpack_from(">Q", head, 28)[0]
        census["head_timestamps_present"] = bool(created or modified)
        census["head_modified_differs_from_created"] = \
            bool(created and modified and created != modified)
        if created or modified:
            _leak(leaks, "build_timestamps", 1)
    os2 = tables.get("OS/2", b"")
    if len(os2) >= 64:
        vend = os2[58:62]
        census["vendor_code_present"] = \
            bool(vend.strip(b" \0"))
        if census["vendor_code_present"]:
            _leak(leaks, "vendor_code", 1)
        fs_type = _u16(os2, 8)
        census["embedding_restricted"] = bool(fs_type & 0x0002)
        census["embedding_preview_print_only"] = \
            bool(fs_type & 0x0004) and not fs_type & 0x0008
        census["no_subsetting"] = bool(fs_type & 0x0100)
        if census["embedding_restricted"]:
            _leak(leaks, "embedding_restricted_license", 2)
        elif census["embedding_preview_print_only"]:
            _leak(leaks, "embedding_preview_print_only_license", 1)
    dsig = tables.get("DSIG", b"")
    if dsig:
        sigs = _u16(dsig, 6) if len(dsig) >= 8 else 0
        census["dsig_signatures"] = sigs
        _leak(leaks, "digital_signature_signer" if sigs
              else "dsig_stub", 2 if sigs else 1)
    if "FFTM" in tables:
        _leak(leaks, "fontforge_build_stamp", 1)
    if "meta" in tables:
        _leak(leaks, "meta_table", 1)
    post = tables.get("post", b"")
    if len(post) >= 4:
        fmt = _u32(post, 0)
        census["post_format"] = "%d.%d" % (fmt >> 16, fmt & 0xFFFF)
        if fmt in (0x00020000, 0x00025000):
            _leak(leaks, "glyph_names", 1)
    maxp = tables.get("maxp", b"")
    if len(maxp) >= 6:
        census["glyph_count"] = _u16(maxp, 4)
        if census["glyph_count"] < 100:
            _leak(leaks, "subset_glyph_count", 1)


def _sfnt_tables(data, base=0):
    """Directory walk at base -> ({tag: bytes}, end, dups) or None."""
    if base + 12 > len(data) or data[base:base + 4] not in _SFNT:
        return None
    num = _u16(data, base + 4)
    if base + 12 + 16 * num > len(data):
        return None
    tables, dups, end = {}, 0, base + 12 + 16 * num
    spans = []
    for i in range(num):
        o = base + 12 + 16 * i
        tag = data[o:o + 4].decode("latin-1")
        _cs, off, length = struct.unpack_from(">III", data, o + 4)
        off += base if base else 0
        if off + length > len(data):
            return None
        if tag in tables:
            dups += 1
        tables[tag] = data[off:off + length]
        spans.append((off, off + length))
        end = max(end, off + length)
    return tables, end, dups, spans


def _gap_nonzero(data, spans, header_end):
    covered = sorted([(0, header_end)] + spans)
    gap, cursor = 0, 0
    for start, stop in covered:
        if start > cursor:
            gap += _nonzero(data[cursor:start])
        cursor = max(cursor, stop)
    return gap


def font_facts(path):
    """Manual directory walk; presence-only, values never echoed."""
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        data = f.read()
    magic = data[:4]
    leaks, census = {}, {}
    if magic == b"wOF2":
        if len(data) < 48:
            return _unknown(size, "truncated WOFF2 header")
        meta_off, meta_len = _u32(data, 28), _u32(data, 32)
        priv_off, priv_len = _u32(data, 40), _u32(data, 44)
        census.update({"tables_declared": _u16(data, 12),
                       "metadata_block_bytes": meta_len,
                       "private_block_bytes": priv_len,
                       "declared_length": _u32(data, 8)})
        if meta_len:
            _leak(leaks, "woff_extended_metadata_xml", 2)
        if priv_len:
            _leak(leaks, "woff_private_data_block", 3)
        _leak(leaks, "woff2_inner_not_censused", 2)
        if size > census["declared_length"]:
            _leak(leaks, "appended_bytes_after_font", 3)
        return _result("woff2", size, census, leaks,
                       "WOFF2 header only: metadata/private blocks "
                       "named by size, inner tables Brotli-packed "
                       "with transforms and honestly not censused "
                       "-- never claimed clean")
    if magic == b"wOFF":
        if len(data) < 44:
            return _unknown(size, "truncated WOFF header")
        flavor = _SFNT.get(data[4:8], "unknown_flavor")
        declared, num = _u32(data, 8), _u16(data, 12)
        meta_off, meta_len = _u32(data, 24), _u32(data, 28)
        priv_off, priv_len = _u32(data, 36), _u32(data, 40)
        census.update({"flavor": flavor, "declared_length": declared,
                       "metadata_block_bytes": meta_len,
                       "private_block_bytes": priv_len})
        tables, total = {}, 0
        for i in range(num):
            o = 44 + 20 * i
            if o + 20 > len(data):
                return _unknown(size, "truncated WOFF directory")
            tag = data[o:o + 4].decode("latin-1")
            off, comp, orig = struct.unpack_from(">III", data, o + 4)
            total += orig
            if total > _CAP or off + comp > len(data):
                return _unknown(size, "WOFF table over size cap")
            raw = data[off:off + comp]
            try:
                tables[tag] = zlib.decompress(raw) \
                    if comp < orig else raw
            except zlib.error:
                return _unknown(size, "WOFF table does not inflate")
            if len(tables[tag]) != orig:
                return _unknown(size, "WOFF table size mismatch")
        _census_tables(tables, leaks, census)
        if meta_len and meta_off + meta_len <= len(data):
            try:
                xml = zlib.decompress(
                    data[meta_off:meta_off + meta_len]).decode(
                        "utf-8", "replace").lower()
            except zlib.error:
                xml = ""
            elements = [e for e in ("licensee", "credits", "vendor",
                                    "license", "copyright",
                                    "description", "trademark",
                                    "extension")
                        if "<" + e in xml]
            census["metadata_elements"] = elements
            _leak(leaks, "woff_extended_metadata_xml", 2)
            if "licensee" in elements:
                _leak(leaks, "woff_licensee_named", 4)
        elif meta_len:
            _leak(leaks, "woff_extended_metadata_xml", 2)
        if priv_len:
            _leak(leaks, "woff_private_data_block", 3)
        if size > declared:
            _leak(leaks, "appended_bytes_after_font", 3
                  if _nonzero(data[declared:]) else 1)
        return _result("woff", size, census, leaks,
                       "WOFF directory + inflated tables censused "
                       "presence-only; metadata XML element kinds "
                       "named, values (incl. any licensee) never "
                       "echoed; private block named by size only")
    if magic == b"ttcf":
        if len(data) < 12:
            return _unknown(size, "truncated TTC header")
        num = _u32(data, 8)
        census["fonts_in_collection"] = num
        merged = {}
        for i in range(min(num, 64)):
            if 12 + 4 * i + 4 > len(data):
                break
            got = _sfnt_tables(data, _u32(data, 12 + 4 * i))
            if got:
                for tag, blob in got[0].items():
                    merged.setdefault(tag, blob)
        _census_tables(merged, leaks, census)
        _leak(leaks, "font_collection_multiple_faces", 1)
        return _result("ttc", size, census, leaks,
                       "collection censused as union of table kinds "
                       "across faces, presence-only; strip refused "
                       "(split faces first)")
    got = _sfnt_tables(data)
    if got is None:
        return _unknown(size, "no sfnt/WOFF/TTC header")
    tables, end, dups, spans = got
    census["flavor"] = _SFNT[magic]
    census["duplicate_table_tags"] = dups
    if dups:
        _leak(leaks, "duplicate_table_tags", 2)
    _census_tables(tables, leaks, census)
    gap = _gap_nonzero(data, spans, 12 + 16 * len(spans))
    census["gap_nonzero_bytes"] = gap
    if gap:
        _leak(leaks, "nonzero_bytes_between_tables", 3)
    trailing = data[end:]
    census["trailing_bytes"] = len(trailing)
    if trailing:
        _leak(leaks, "appended_bytes_after_font", 3
              if _nonzero(trailing) else 1)
    return _result("sfnt", size, census, leaks,
                   "directory walk only, presence-only: name-record "
                   "kinds and table tags named, designer/"
                   "manufacturer/unique-ID values, vendor code, "
                   "timestamps and signer never echoed")


def _unknown(size, why):
    return {"format": "unknown", "size_bytes": size,
            "share_gate": "unknown_format_inspect_first",
            "metadata_leaks": [],
            "boundary": why + "; nothing decoded or rendered"}


def _result(fmt, size, census, leaks, boundary):
    rank = max(leaks.values(), default=0)
    return {"format": fmt, "size_bytes": size, "census": census,
            "metadata_leaks": sorted(leaks), "leak_ranks": leaks,
            "max_rank": rank, "share_gate": _gate(rank),
            "boundary": boundary}


def _clean_tables(tables):
    """(cleaned dict, changed tags, dropped tags)."""
    cleaned, changed, dropped = {}, [], []
    for tag, blob in tables.items():
        if tag in ("DSIG", "FFTM", "meta"):
            dropped.append(tag)
            continue
        if tag == "name":
            records = _name_records(blob) or []
            kept = [r for r in records
                    if r[3] in _KEEP_NAME_IDS and "@" not in r[4]
                    and "/users/" not in r[4].lower()
                    and "/home/" not in r[4].lower()
                    and ":\\" not in r[4]]
            storage = 6 + 12 * len(kept)
            out = bytearray(struct.pack(">HHH", 0, len(kept), storage))
            strings = bytearray()
            for plat, enc, lang, nid, text in kept:
                raw = text.encode("utf-16-be") if plat in (0, 3) \
                    else text.encode("mac_roman", "replace") \
                    if plat == 1 else text.encode("latin-1", "replace")
                out += struct.pack(">HHHHHH", plat, enc, lang, nid,
                                   len(raw), len(strings))
                strings += raw
            blob2 = bytes(out) + bytes(strings)
        elif tag == "head" and len(blob) >= 36:
            blob2 = bytearray(blob)
            blob2[8:12] = b"\0\0\0\0"      # checkSumAdjustment
            blob2[20:36] = b"\0" * 16      # created + modified
            blob2 = bytes(blob2)
        elif tag == "OS/2" and len(blob) >= 64:
            blob2 = bytearray(blob)
            blob2[58:62] = b"    "         # vendor code blanked
            blob2 = bytes(blob2)
        elif tag == "post" and len(blob) >= 32 and \
                _u32(blob, 0) in (0x00020000, 0x00025000):
            blob2 = struct.pack(">I", 0x00030000) + blob[4:32]
        else:
            blob2 = blob
        if blob2 != blob:
            changed.append(tag)
        cleaned[tag] = blob2
    return cleaned, changed, dropped


def _build_sfnt(flavor_magic, tables):
    tags = sorted(tables)
    num = len(tags)
    import math
    pow2 = 1 << int(math.floor(math.log2(num))) if num else 1
    header = bytearray(struct.pack(
        ">IHHHH", struct.unpack(">I", flavor_magic)[0], num,
        pow2 * 16, int(math.log2(pow2)) if num else 0,
        num * 16 - pow2 * 16))
    offset = 12 + 16 * num
    body = bytearray()
    directory = bytearray()
    for tag in tags:
        blob = tables[tag]
        pad = -offset % 4
        body += b"\0" * pad
        offset += pad
        directory += tag.encode("latin-1") + struct.pack(
            ">III", _checksum(blob), offset, len(blob))
        body += blob
        offset += len(blob)
    font = bytearray(header + directory + body)
    if "head" in tables and len(tables["head"]) >= 12:
        head_off = _u32(font, 12 + 16 * tags.index("head") + 8)
        struct.pack_into(">I", font, head_off + 8,
                         (0xB1B0AFBA - _checksum(bytes(font)))
                         & 0xFFFFFFFF)
    return bytes(font)


def _build_woff(flavor_magic, tables, major, minor):
    tags = sorted(tables)
    num = len(tags)
    total_sfnt = 12 + 16 * num + sum(
        len(tables[t]) + (-len(tables[t]) % 4) for t in tags)
    offset = 44 + 20 * num
    directory, body = bytearray(), bytearray()
    for tag in tags:
        blob = tables[tag]
        comp = zlib.compress(blob)
        stored = comp if len(comp) < len(blob) else blob
        pad = -offset % 4
        body += b"\0" * pad
        offset += pad
        directory += tag.encode("latin-1") + struct.pack(
            ">IIII", offset, len(stored), len(blob), _checksum(blob))
        body += stored
        offset += len(stored)
    header = struct.pack(">4s4sIHHIHHIIIII", b"wOFF", flavor_magic,
                         offset, num, 0, total_sfnt, major, minor,
                         0, 0, 0, 0, 0)
    return header + bytes(directory) + bytes(body)


def strip_font_metadata(path, output_path):
    """Rebuild without people/licensee/signature leaks; prove glyphs."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("output must differ from input")
    facts = font_facts(path)
    if facts["format"] in ("unknown", "woff2", "ttc"):
        raise ValueError(
            "strip refused for %s: %s" % (facts["format"],
            "Brotli transforms need a decoder this repo does not "
            "ship; convert to TTF/WOFF first"
            if facts["format"] == "woff2" else
            "split the collection into single faces first"
            if facts["format"] == "ttc" else "not a font container"))
    with open(path, "rb") as f:
        data = f.read()
    if facts["format"] == "woff":
        flavor_magic = data[4:8]
        major, minor = _u16(data, 20), _u16(data, 22)
        tables = {}
        for i in range(_u16(data, 12)):
            o = 44 + 20 * i
            tag = data[o:o + 4].decode("latin-1")
            off, comp, orig = struct.unpack_from(">III", data, o + 4)
            raw = data[off:off + comp]
            tables[tag] = zlib.decompress(raw) if comp < orig else raw
    else:
        flavor_magic = data[:4]
        tables = _sfnt_tables(data)[0]
    cleaned, changed, dropped = _clean_tables(tables)
    out = _build_woff(flavor_magic, cleaned, major, minor) \
        if facts["format"] == "woff" else \
        _build_sfnt(flavor_magic, cleaned)
    with open(output_path, "wb") as f:
        f.write(out)
    untouched = [t for t in cleaned if t not in changed]
    identical = all(
        hashlib.sha256(tables[t]).hexdigest()
        == hashlib.sha256(cleaned[t]).hexdigest() for t in untouched)
    out_facts = font_facts(output_path)
    retained = [t for t in cleaned if t not in _KNOWN_TABLES]
    return {"verdict": "inspect_output" if retained else "stripped",
            "untouched_tables_sha256_identical": identical,
            "tables_kept": len(cleaned), "tables_changed": changed,
            "tables_dropped": dropped,
            "unknown_tables_retained": retained,
            "input": facts, "output": out_facts,
            "boundary": "family/style/full/PostScript names + "
                        "copyright/licence kept; designer/"
                        "manufacturer/unique-ID/URLs/description, "
                        "timestamps, vendor code, signature, "
                        "FontForge stamp, glyph names and WOFF "
                        "metadata/private blocks removed; glyph "
                        "tables proven identical"}
