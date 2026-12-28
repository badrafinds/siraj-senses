"""7z container mirror: the password hides contents, not inventory
-- unless header encryption was on.

A .7z is a 32-byte signature header, packed streams, and a header
at the very end holding every name, size, CRC, timestamp and
attribute. That header is usually compressed (LZMA/LZMA2) but NOT
encrypted, so anyone can list the archive without the password:
content encryption alone hides bytes, not the inventory. Only
-mhe=on (an AES-256 coder in the encoded header) hides names.
Inside, FilesInfo carries creation/access/modification FILETIMEs
(100ns ticks -- access time says when the creator last read it),
Windows attributes with an optional Unix mode in the high bits
(symlink/setuid/world-writable/hidden/system), empty-stream /
empty-file vectors, and anti-items: deletion markers from an
archive update that still name the deleted files. kDummy padding
can hide arbitrary bytes. Bytes after the next header survive
every extraction. Solid folders (one stream for many files) and
BCJ filters (executable content) are named from the coder chain.

sevenzip_facts() walks the signature + header manually, decodes
an encoded header only with stdlib Copy/LZMA1/LZMA2 under a cap,
presence-only: names classified by category, never echoed, times
and attribute values never echoed, nothing extracted.
strip_sevenzip_metadata() rebuilds signature + packed streams +
a plain header with creation/access/modification times, Windows
attributes and dummy padding dropped, packed payload SHA-256
proven identical, facts re-run on the output. Encrypted or
undecodable headers are refused honestly; entry names and
anti-items are kept (renaming/deleting breaks the archive), so
they stay named warnings.
"""
import hashlib
import lzma
import os
import struct
import zlib

_SIG = b"7z\xbc\xaf'\x1c"
_CAP = 64 * 1024 * 1024
_SENSITIVE = (".ssh/", "id_rsa", "id_ed25519", ".env", ".aws/",
              ".gnupg/", "credentials", ".pem", ".key", ".p12",
              "wallet", "seed phrase", "password")
_JUNK = {".ds_store", "thumbs.db", "desktop.ini"}
_CODERS = {
    b"\x00": "copy", b"\x03\x01\x01": "lzma1", b"\x21": "lzma2",
    b"\x03\x03\x01\x03": "bcj_x86", b"\x03\x03\x01\x1b": "bcj2",
    b"\x03\x03\x01\x04": "bcj_powerpc", b"\x03\x03\x01\x06": "bcj_ia64",
    b"\x03\x03\x01\x07": "bcj_arm", b"\x03\x03\x01\x08": "bcj_arml",
    b"\x03\x03\x01\x09": "bcj_sparc", b"\x04\x01": "delta",
    b"\x06\xf1\x07\x01": "aes256", b"\x04\xf7\x11\x01": "ppmd",
    b"\x04\xf7\x11\x02": "bzip2", b"\x04\xf7\x11\x03": "deflate",
    b"\x04\xf7\x11\x04": "deflate64", b"\x04\xf7\x11\x05": "zstd",
    b"\x04\xf7\x11\x06": "brotli", b"\x04\xf7\x11\x07": "lz4",
}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


class _R:
    def __init__(self, data, pos=0):
        self.d, self.p = data, pos

    def byte(self):
        if self.p >= len(self.d):
            raise ValueError("truncated")
        b = self.d[self.p]
        self.p += 1
        return b

    def bytes(self, n):
        if n < 0 or self.p + n > len(self.d):
            raise ValueError("truncated")
        out = self.d[self.p:self.p + n]
        self.p += n
        return out

    def varint(self):
        first = self.byte()
        mask, extra = 0x80, 0
        while first & mask:
            extra += 1
            mask >>= 1
        if extra == 0:
            return first & 0x7F
        if extra > 8:
            raise ValueError("varint too long")
        raw = self.bytes(extra)
        value = int.from_bytes(raw, "little")
        if extra == 8:
            return value
        return value | ((first & (mask - 1)) << (8 * extra))

    def bits(self, n):
        out = []
        for _ in range((n + 7) // 8):
            b = self.byte()
            out.extend(bool(b & (0x80 >> i)) for i in range(8))
        return out[:n]


def _varint_bytes(v):
    if v < 0x80:
        return bytes([v])
    if v >= (1 << 56):
        return b"\xff" + v.to_bytes(8, "little")
    for extra in range(1, 8):
        if v < (1 << (7 + 7 * extra)):
            top = v >> (8 * extra)
            first = ((0xFF << (8 - extra)) & 0xFF) | top
            return bytes([first]) + \
                (v & ((1 << (8 * extra)) - 1)).to_bytes(
                    extra, "little")
    raise ValueError("varint too large")


def _crcs(r, n):
    if r.byte():
        r.bytes(4 * n)
        return n
    defined = r.bits(n)
    r.bytes(4 * sum(defined))
    return sum(defined)


def _folder(r):
    coders = []
    for _ in range(r.varint()):
        b = r.byte()
        cid = r.bytes(b & 0x0F)
        n_in = n_out = 1
        if b & 0x10:
            n_in, n_out = r.varint(), r.varint()
        attrs = r.bytes(r.varint()) if b & 0x20 else b""
        coders.append({"id": cid, "name": _CODERS.get(
            cid, "coder_" + cid.hex()), "attrs": attrs,
            "n_in": n_in, "n_out": n_out})
    total_in = sum(c["n_in"] for c in coders)
    total_out = sum(c["n_out"] for c in coders)
    for _ in range(max(total_out - 1, 0)):
        r.varint(); r.varint()
    packed = total_in - max(total_out - 1, 0)
    if packed > 1:
        for _ in range(packed):
            r.varint()
    return {"coders": coders, "n_in": total_in, "n_out": total_out}


def _streams_info(r):
    """Parse StreamsInfo; return dict, reader left past kEnd."""
    info = {"pack_pos": None, "pack_sizes": [], "folders": [],
            "unpack_sizes": []}
    while True:
        nid = r.byte()
        if nid == 0x00:
            return info
        if nid == 0x06:  # PackInfo
            info["pack_pos"] = r.varint()
            n = r.varint()
            while True:
                sub = r.byte()
                if sub == 0x00:
                    break
                if sub == 0x09:
                    info["pack_sizes"] = [r.varint()
                                          for _ in range(n)]
                elif sub == 0x0A:
                    _crcs(r, n)
                else:
                    raise ValueError(f"pack info id {sub}")
        elif nid == 0x07:  # UnpackInfo
            if r.byte() != 0x0B:
                raise ValueError("unpack info without folder id")
            n = r.varint()
            if r.byte():  # external folders: not censused inline
                r.varint()
                raise ValueError("external folders")
            info["folders"] = [_folder(r) for _ in range(n)]
            if r.byte() != 0x0C:
                raise ValueError("unpack info without sizes")
            info["unpack_sizes"] = [
                [r.varint() for _ in range(f["n_out"])]
                for f in info["folders"]]
            nxt = r.byte()
            if nxt == 0x0A:
                _crcs(r, n)
                nxt = r.byte()
            if nxt != 0x00:
                raise ValueError("unpack info not closed")
        elif nid == 0x08:  # SubStreamsInfo
            n_sub = [1] * len(info["folders"])
            while True:
                sub = r.byte()
                if sub == 0x00:
                    break
                if sub == 0x0D:
                    n_sub = [r.varint() for _ in info["folders"]]
                elif sub == 0x09:
                    for i, cnt in enumerate(n_sub):
                        for _ in range(max(cnt - 1, 0)):
                            r.varint()
                elif sub == 0x0A:
                    # CRCs for substreams whose folder count != 1
                    # (all-defined form covers every substream)
                    total = sum(n_sub)
                    if r.byte():
                        r.bytes(4 * total)
                    else:
                        defined = r.bits(total)
                        r.bytes(4 * sum(defined))
                else:
                    raise ValueError(f"substreams id {sub}")
            info["substreams"] = n_sub
        else:
            raise ValueError(f"streams info id {nid}")


def _files_info(r, leaks, census):
    """Parse FilesInfo body (after kFilesInfo). Returns
    (num_files, [(prop_id, raw_slice)], names)."""
    start = r.p
    num = r.varint()
    census["entries"] = num
    props, names = [], []
    empty_stream, anti = [], []
    while True:
        prop_start = r.p
        pid = r.byte()
        if pid == 0x00:
            break
        size = r.varint()
        body_start = r.p
        body = r.bytes(size)
        props.append((pid, r.d[prop_start:r.p]))
        br = _R(body)
        try:
            if pid == 0x0E:
                empty_stream = br.bits(num)
                census["empty_stream_entries"] = sum(empty_stream)
            elif pid == 0x0F:
                census["empty_files"] = sum(
                    br.bits(sum(empty_stream)))
            elif pid == 0x10:
                anti = br.bits(sum(empty_stream))
                census["anti_items"] = sum(anti)
                if any(anti):
                    _leak(leaks, "anti_items_deleted_names_kept", 3)
            elif pid == 0x11:
                if br.byte():
                    _leak(leaks, "external_entry_names", 2)
                    br.varint()
                else:
                    for _ in range(num):
                        chars = bytearray()
                        while True:
                            pair = br.bytes(2)
                            if pair == b"\x00\x00":
                                break
                            chars += pair
                        names.append(chars.decode(
                            "utf-16-le", "replace"))
            elif pid in (0x12, 0x13, 0x14):
                kind = {0x12: ("creation_times", 2),
                        0x13: ("access_times", 2),
                        0x14: ("modification_times", 1)}[pid]
                defined = ([True] * num if br.byte()
                           else br.bits(num))
                if br.byte():
                    _leak(leaks, "external_timestamps", 2)
                else:
                    census[kind[0]] = sum(defined)
                    if any(defined):
                        _leak(leaks, kind[0] + "_filetime", kind[1])
            elif pid == 0x15:
                defined = ([True] * num if br.byte()
                           else br.bits(num))
                if br.byte():
                    _leak(leaks, "external_attributes", 2)
                else:
                    census["attributed_entries"] = sum(defined)
                    for _ in range(sum(defined)):
                        attr = struct.unpack("<I", br.bytes(4))[0]
                        if attr & 0x02:
                            _leak(leaks, "hidden_attribute", 2)
                        if attr & 0x04:
                            _leak(leaks, "system_attribute", 2)
                        if attr & 0x0400:
                            _leak(leaks, "reparse_point_attribute", 2)
                        if attr & 0x8000:  # unix mode in high bits
                            mode = attr >> 16
                            census["unix_mode_entries"] = \
                                census.get("unix_mode_entries", 0) + 1
                            if (mode & 0o170000) == 0o120000:
                                _leak(leaks, "symlink_entry", 3)
                            if mode & 0o6000:
                                _leak(leaks, "setuid_setgid_entry", 3)
                            if mode & 0o002:
                                _leak(leaks,
                                      "world_writable_entry", 2)
                            if mode & 0o111:
                                _leak(leaks, "executable_entry", 1)
            elif pid == 0x19:
                census["dummy_padding_bytes"] = size
                if any(body):
                    _leak(leaks, "nonzero_dummy_padding", 3)
                elif size:
                    _leak(leaks, "dummy_padding", 1)
            else:
                _leak(leaks, "unknown_files_property", 2)
        except (ValueError, struct.error):
            _leak(leaks, "files_property_unparseable", 2)
    census["_files_raw_len"] = r.p - start
    return num, props, names


def _parse_header(data, leaks, census):
    """Parse a plain header. Returns segment dict for strip."""
    r = _R(data)
    if r.byte() != 0x01:
        raise ValueError("not a plain header")
    seg = {"pre_files": [], "main": None, "files": None,
           "additional": False}
    while True:
        pos = r.p
        nid = r.byte()
        if nid == 0x00:
            seg["tail_bytes"] = len(data) - r.p
            return seg
        if nid == 0x02:  # archive properties
            while True:
                t = r.byte()
                if t == 0x00:
                    break
                r.bytes(r.varint())
            seg["pre_files"].append(data[pos:r.p])
        elif nid == 0x03:
            seg["additional"] = True
            _streams_info(r)
            seg["pre_files"].append(data[pos:r.p])
        elif nid == 0x04:
            info = _streams_info(r)
            seg["main"] = info
            seg["main_raw"] = data[pos:r.p]
            seg["main_pack_pos_rel"] = None
        elif nid == 0x05:
            num, props, names = _files_info(r, leaks, census)
            seg["files"] = (num, props, names)
        else:
            raise ValueError(f"header id {nid}")


def _decode_encoded(data, info, leaks, census):
    """Decode encoded-header folder with stdlib coders only.
    Returns plain header bytes or None (named in leaks)."""
    folders = info["folders"]
    coders = [c["name"] for f in folders for c in f["coders"]]
    census["header_coders"] = sorted(set(coders))
    if "aes256" in coders:
        _leak(leaks, "header_encrypted_not_censused", 2)
        return None
    if len(folders) != 1 or len(folders[0]["coders"]) != 1 or \
            info["pack_pos"] is None or len(info["pack_sizes"]) != 1:
        _leak(leaks, "encoded_header_not_censused", 2)
        return None
    coder = folders[0]["coders"][0]
    start = 32 + info["pack_pos"]
    packed = data[start:start + info["pack_sizes"][0]]
    if len(packed) != info["pack_sizes"][0]:
        _leak(leaks, "encoded_header_truncated", 3)
        return None
    unpack = info["unpack_sizes"][0][0] \
        if info["unpack_sizes"] else 0
    if unpack > _CAP:
        _leak(leaks, "encoded_header_oversized_not_censused", 2)
        return None
    try:
        if coder["name"] == "copy":
            out = packed
        elif coder["name"] == "lzma1":
            props, dict_size = coder["attrs"][0], struct.unpack(
                "<I", coder["attrs"][1:5])[0]
            filt = [{"id": lzma.FILTER_LZMA1,
                     "dict_size": max(dict_size, 4096),
                     "lc": props % 9, "lp": (props // 9) % 5,
                     "pb": props // 45}]
            out = lzma.decompress(packed, format=lzma.FORMAT_RAW,
                                  filters=filt)
        elif coder["name"] == "lzma2":
            prop = coder["attrs"][0]
            dict_size = 0xFFFFFFFF if prop == 40 else \
                (2 | (prop & 1)) << (prop // 2 + 11)
            filt = [{"id": lzma.FILTER_LZMA2,
                     "dict_size": min(dict_size, 1 << 30)}]
            out = lzma.decompress(packed, format=lzma.FORMAT_RAW,
                                  filters=filt)
        else:
            _leak(leaks, "encoded_header_not_censused", 2)
            return None
    except (lzma.LZMAError, IndexError, struct.error):
        _leak(leaks, "encoded_header_undecodable", 3)
        return None
    if unpack and len(out) != unpack:
        _leak(leaks, "encoded_header_size_mismatch", 3)
    return out[:_CAP]


def _load(path):
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        data = f.read()
    return size, data


def sevenzip_facts(path):
    """7z container facts, zero models, nothing extracted.

    Presence-only census (header encryption vs names-visible,
    creation/access/modification FILETIMEs, Windows/Unix
    attributes, anti-items, dummy padding, coder chain, solid
    folders, appended bytes), one share_gate. Names, times and
    attribute values never echoed."""
    size, data = _load(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if len(data) < 32 or data[:6] != _SIG:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no 7z signature; nothing extracted "
                            "or decoded"}
    leaks, census = {}, {}
    census["version"] = [data[6], data[7]]
    start_crc, next_off, next_size, next_crc = struct.unpack_from(
        "<IQQI", data, 8)
    if zlib.crc32(data[12:32]) & 0xFFFFFFFF != start_crc:
        _leak(leaks, "start_header_crc_mismatch", 3)
    header_at = 32 + next_off
    header = data[header_at:header_at + next_size]
    trailing = len(data) - (header_at + next_size)
    if trailing > 0:
        _leak(leaks, "appended_bytes_after_header",
              3 if trailing >= 64 else 2)
    elif trailing < 0 or len(header) != next_size:
        _leak(leaks, "header_truncated", 3)
        trailing = max(trailing, 0)
    if header and zlib.crc32(header) & 0xFFFFFFFF != next_crc:
        _leak(leaks, "next_header_crc_mismatch", 3)
    census["packed_bytes_claimed"] = next_off
    census["header_bytes"] = next_size
    seg, header_kind = None, "unknown"
    try:
        if header[:1] == b"\x17":
            header_kind = "encoded"
            r = _R(header, 1)
            info = _streams_info(r)
            plain = _decode_encoded(data, info, leaks, census)
            if plain is not None:
                seg = _parse_header(plain, leaks, census)
                header_kind = "encoded_decoded"
        elif header[:1] == b"\x01":
            header_kind = "plain"
            seg = _parse_header(header, leaks, census)
        elif header:
            _leak(leaks, "header_kind_unknown", 2)
    except ValueError:
        _leak(leaks, "header_unparseable", 3)
    census["header_kind"] = header_kind
    names = []
    if seg is not None:
        if seg.get("tail_bytes"):
            _leak(leaks, "bytes_after_header_end", 2)
        main = seg.get("main")
        if main:
            coders = [c["name"] for f in main["folders"]
                      for c in f["coders"]]
            census["coders"] = sorted(set(coders))
            census["folders"] = len(main["folders"])
            census["packed_streams"] = len(main["pack_sizes"])
            census["uncompressed_bytes_claimed"] = sum(
                s for f in main["unpack_sizes"] for s in f)
            if "aes256" in coders:
                # names were readable above: password hid bytes,
                # not the inventory
                _leak(leaks,
                      "encrypted_contents_names_still_visible", 2)
            if any(c.startswith("bcj") for c in coders):
                _leak(leaks, "bcj_executable_filter", 1)
            if len(main["folders"]) == 1 and \
                    census.get("entries", 0) > 1 and \
                    census.get("empty_stream_entries", 0) < \
                    census.get("entries", 0) - 1:
                _leak(leaks, "solid_archive_one_stream", 1)
        if seg.get("files"):
            names = seg["files"][2]
    lower = [n.lower() for n in names]
    if names:
        census["extensions"] = sorted({
            os.path.splitext(n)[1].lower().lstrip(".")
            for n in names if "." in os.path.basename(
                n.replace("\\", "/"))})
        if len(set(names)) != len(names):
            _leak(leaks, "duplicate_entry_names", 3)
        if len(set(lower)) != len(lower) and \
                len(set(names)) == len(names):
            _leak(leaks, "case_colliding_entry_names", 2)
    for name, low in zip(names, lower):
        norm = low.replace("\\", "/")
        base = os.path.basename(norm.rstrip("/"))
        if norm.startswith("__macosx/") or base.startswith("._") \
                or base in _JUNK:
            _leak(leaks, "os_junk_entry", 2)
        if name.startswith(("/", "\\")) or \
                (len(name) > 2 and name[1] == ":"):
            _leak(leaks, "absolute_path_entry", 3)
        if ".." in norm.split("/"):
            _leak(leaks, "traversal_path_entry", 3)
        if any(s in norm for s in _SENSITIVE):
            _leak(leaks, "sensitive_named_entry", 4)
    census.pop("_files_raw_len", None)
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "7z", "size_bytes": size,
        "extension_mismatch": bool(ext) and ext not in ("7z",),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": trailing,
        "trailing_kind": "appended_after_header" if trailing
        else None,
        "share_gate": _gate(rank),
        "boundary": "header census only; entry contents are not "
                    "extracted, scanned or claimed clean -- a "
                    "clean archive of dirty files still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _plain_header_and_packed(data):
    """Return (seg, packed_bytes) or raise ValueError."""
    start_crc, next_off, next_size, _ = struct.unpack_from(
        "<IQQI", data, 8)
    header = data[32 + next_off:32 + next_off + next_size]
    leaks, census = {}, {}
    if header[:1] == b"\x17":
        info = _streams_info(_R(header, 1))
        plain = _decode_encoded(data, info, leaks, census)
        if plain is None:
            raise ValueError(
                "encoded header cannot be decoded here "
                "(encrypted or unsupported coder); nothing written")
    elif header[:1] == b"\x01":
        plain = header
    else:
        raise ValueError("no plain/encoded header; nothing written")
    seg = _parse_header(plain, leaks, census)
    if seg.get("additional"):
        raise ValueError("additional streams present; "
                         "nothing written")
    main = seg.get("main")
    if main and main["pack_sizes"]:
        start = 32 + (main["pack_pos"] or 0)
        packed = data[start:start + sum(main["pack_sizes"])]
        if len(packed) != sum(main["pack_sizes"]):
            raise ValueError("packed streams truncated; "
                             "nothing written")
    else:
        packed = b""
    return seg, packed


def strip_sevenzip_metadata(path, output_path):
    """Rebuild a 7z without header-level leaks.

    Drops creation/access/modification FILETIMEs, Windows/Unix
    attributes and dummy padding from FilesInfo, writes a plain
    header (old encoded-header bytes are not carried over),
    drops appended bytes, packed payload SHA-256 proven
    identical, sevenzip_facts re-run on the output. Encrypted /
    undecodable headers refused; names and anti-items kept, so
    sensitive names stay a named warning."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = sevenzip_facts(path)
    if before["format"] != "7z":
        raise ValueError("not a 7z archive by signature; "
                         "nothing written")
    _, data = _load(path)
    seg, packed = _plain_header_and_packed(data)
    warnings = []
    out = bytearray(b"\x01")
    for chunk in seg["pre_files"]:
        out += chunk
    if seg.get("main") is not None:
        raw = seg["main_raw"]
        # patch PackPos to 0: main streams now start at byte 32.
        # Layout: 04, then StreamsInfo; find PackInfo id 06 as the
        # first streams element and rewrite its first varint.
        if seg["main"]["pack_pos"]:
            r = _R(raw, 1)
            if r.byte() != 0x06:
                raise ValueError("pack info not first; "
                                 "nothing written")
            pos_at = r.p
            r.varint()
            raw = raw[:pos_at] + b"\x00" + raw[r.p:]
        out += raw
    dropped = []
    if seg.get("files"):
        num, props, _names = seg["files"]
        out += b"\x05" + _varint_bytes(num)
        for pid, raw in props:
            if pid in (0x12, 0x13, 0x14, 0x15, 0x19):
                dropped.append({0x12: "creation_times",
                                0x13: "access_times",
                                0x14: "modification_times",
                                0x15: "attributes",
                                0x19: "dummy_padding"}[pid])
                continue
            out += raw
        out += b"\x00"
    out += b"\x00"
    header = bytes(out)
    start = struct.pack("<QQI", len(packed), len(header),
                        zlib.crc32(header) & 0xFFFFFFFF)
    sig = _SIG + bytes([data[6], data[7]]) + struct.pack(
        "<I", zlib.crc32(start) & 0xFFFFFFFF) + start
    with open(output_path, "wb") as f:
        f.write(sig + packed + header)
    _, out_data = _load(output_path)
    _seg2, packed2 = _plain_header_and_packed(out_data)
    identical = hashlib.sha256(packed).hexdigest() == \
        hashlib.sha256(packed2).hexdigest()
    leaks = set(before["metadata_leaks"])
    if "sensitive_named_entry" in leaks:
        warnings.append("sensitive-named entries kept by name "
                        "(renaming would break the archive) -- "
                        "inspect before sharing")
    if "anti_items_deleted_names_kept" in leaks:
        warnings.append("anti-items kept: deleted entry names "
                        "still listed -- inspect before sharing")
    if "encrypted_contents_names_still_visible" in leaks:
        warnings.append("contents encrypted but names still "
                        "visible without the password")
    warnings.append("entry contents are byte-identical, not "
                    "cleaned: strip each file before archiving")
    after = sevenzip_facts(output_path)
    verdict = ("clean" if after["share_gate"] in (
        "clean_to_share", "share_with_note") and identical
        and not warnings[:-1] else "inspect_output")
    return {"verdict": verdict, "payload_identical": identical,
            "properties_dropped": sorted(set(dropped)),
            "share_gate_before": before["share_gate"],
            "share_gate_after": after["share_gate"],
            "leaks_before": before["metadata_leaks"],
            "leaks_after": after["metadata_leaks"],
            "warnings": warnings}
