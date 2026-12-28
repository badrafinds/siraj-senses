"""TAR container mirror: the tarball names its creator outright.

ZIP at least hides owner names behind numeric extras; ustar writes
uname/gname as plain text in every 512-byte header, plus uid/gid,
mode and mtime. Pax extended headers (type x/g) add what the header
cannot hold: atime/ctime (when you last READ the file, not just
wrote it), free-text comment, SCHILY.xattr.* extended attributes
(quarantine/ACL bytes), security.* labels, GNU.volume.label /
GNU.dumpdir, and the PaxHeaders.<pid> path itself leaks the
creator's process id. GNU longname/longlink (L/K) entries, sparse
maps, volume headers, symlink/hardlink targets, device/FIFO nodes
and setuid bits ride along; bytes after the two zero end-blocks
survive every untar. A gzip wrapper hides none of it from anyone
who decompresses -- and its own header can carry the original
filename and mtime.

tar_facts() walks 512-byte blocks manually (gzip/xz/bzip2 inner
censused under a decompression cap; zstd frame-walked only --
skippable user-data frames, dictionary ID, declared size,
concatenated frames -- inner honestly not censused), presence-only: member names, owner
names, link targets, pax values and times are never echoed, only
leak kinds and pax KEY names. Nothing is extracted.
strip_tar_metadata() rebuilds plain ustar: uname/gname blank,
uid/gid/mtime zero, modes normalised, pax/GNU/junk entries dropped,
payloads SHA-256 proven identical, tar_facts re-run on the output.
Symlink/hardlink/device/sparse/duplicate/traversal archives and
names that cannot fit ustar are refused honestly; entry names are
kept, so a sensitive name stays a named warning.
"""
import bz2
import gzip
import hashlib
import lzma
import os

from .archive import _gate, _is_junk, _leak, _SENSITIVE

_BLOCK = 512
_GZIP_CAP = 64 * 1024 * 1024
_PAX_KINDS = {
    "atime": ("pax_atime_last_read", 2),
    "ctime": ("pax_ctime", 2),
    "comment": ("pax_comment", 2),
    "uname": ("owner_name_in_header", 3),
    "gname": ("owner_name_in_header", 3),
    "uid": ("numeric_uid_gid", 2), "gid": ("numeric_uid_gid", 2),
    "GNU.volume.label": ("volume_label", 2),
    "GNU.volume.filename": ("volume_label", 2),
    "GNU.dumpdir": ("gnu_dumpdir_listing", 3),
    "GNU.sparse.major": ("sparse_file_map", 2),
    "GNU.sparse.minor": ("sparse_file_map", 2),
    "GNU.sparse.name": ("sparse_file_map", 2),
    "GNU.sparse.realsize": ("sparse_file_map", 2),
    "SCHILY.dev": ("device_numbers", 2),
    "SCHILY.ino": ("inode_numbers", 2),
    "SCHILY.nlink": ("inode_numbers", 1),
    "hdrcharset": ("pax_hdrcharset", 1),
    "path": ("pax_long_path", 1), "linkpath": ("pax_long_path", 1),
    "size": ("pax_size_override", 1), "mtime": ("pax_mtime", 1),
}


def _text(raw):
    return raw.split(b"\0", 1)[0].decode("utf-8", "replace")


def _num(raw):
    """Octal or GNU base-256 numeric field; None if unreadable."""
    if raw and raw[0] & 0x80:  # base-256 binary
        val = raw[0] & 0x7F
        for b in raw[1:]:
            val = (val << 8) | b
        return val
    s = raw.split(b"\0", 1)[0].strip()
    if not s:
        return 0
    try:
        return int(s, 8)
    except ValueError:
        return None


def _checksum_ok(block):
    stored = _num(block[148:156])
    if stored is None:
        return False
    unsigned = sum(block[:148]) + 8 * 32 + sum(block[156:])
    signed = sum(b if b < 128 else b - 256 for b in block[:148]) \
        + 8 * 32 + sum(b if b < 128 else b - 256 for b in block[156:])
    return stored in (unsigned, signed)


def _pax_keys(data):
    """Pax record keys only -- values never leave this function."""
    keys, pos = [], 0
    while pos < len(data):
        sp = data.find(b" ", pos)
        if sp == -1:
            break
        try:
            length = int(data[pos:sp])
        except ValueError:
            break
        if length <= 0 or pos + length > len(data):
            break
        rec = data[sp + 1:pos + length].rstrip(b"\n")
        if b"=" in rec:
            keys.append(rec.split(b"=", 1)[0].decode("utf-8", "replace"))
        pos += length
    return keys


def _walk(data):
    """Yield (header_dict, payload_bytes) per member; stops at the
    zero end-blocks. Returns (members, trailing_nonzero, truncated)."""
    members, pos, truncated = [], 0, False
    while pos + _BLOCK <= len(data):
        block = data[pos:pos + _BLOCK]
        if block == b"\0" * _BLOCK:
            rest = data[pos:]
            return members, any(rest), False
        if not _checksum_ok(block):
            return members, False, True
        size = _num(block[124:136])
        if size is None or size < 0:
            return members, False, True
        magic = block[257:263]
        name = _text(block[0:100])
        prefix = _text(block[345:500]) if magic.startswith(b"ustar") \
            and block[257:265] != b"ustar  \0" else ""
        if prefix:
            name = prefix + "/" + name
        payload_start = pos + _BLOCK
        payload = data[payload_start:payload_start + size]
        if len(payload) < size:
            truncated = True
        members.append({
            "name": name, "mode": _num(block[100:108]) or 0,
            "uid": _num(block[108:116]), "gid": _num(block[116:124]),
            "size": size, "mtime": _num(block[136:148]),
            "type": chr(block[156]) if block[156] else "0",
            "linkname": _text(block[157:257]),
            "magic": "gnu" if block[257:265] == b"ustar  \0"
                     else "ustar" if magic.startswith(b"ustar")
                     else "v7",
            "uname": _text(block[265:297]),
            "gname": _text(block[297:329]),
            "devmajor": _num(block[329:337]),
            "devminor": _num(block[337:345]),
            "payload": payload,
        })
        pos = payload_start + ((size + _BLOCK - 1) // _BLOCK) * _BLOCK
    return members, False, truncated or pos < len(data)


_XZ_CHECKS = {0: "none", 1: "crc32", 4: "crc64", 10: "sha256"}
_XZ_FILTERS = {0x01: "delta", 0x04: "bcj_x86", 0x05: "bcj_powerpc",
               0x06: "bcj_ia64", 0x07: "bcj_arm", 0x08: "bcj_armthumb",
               0x09: "bcj_sparc", 0x0A: "bcj_arm64", 0x21: "lzma2"}


def _varint(raw, pos):
    val, shift = 0, 0
    while pos < len(raw) and shift < 63:
        b = raw[pos]; pos += 1
        val |= (b & 0x7F) << shift; shift += 7
        if not b & 0x80:
            return val, pos
    return None, pos


def _xz_census(raw, leaks):
    """Stream flags + first block filter chain; no decompression."""
    census = {}
    if len(raw) < 12:
        _leak(leaks, "xz_truncated_header", 3)
        return census
    check = raw[7] & 0x0F
    census["xz_check"] = _XZ_CHECKS.get(check, "unknown")
    if check == 0:
        _leak(leaks, "xz_no_integrity_check", 2)
    elif check not in _XZ_CHECKS:
        _leak(leaks, "xz_unknown_check_type", 3)
    if raw[6] or raw[7] & 0xF0:
        _leak(leaks, "xz_reserved_flag_bits_set", 3)
    if len(raw) > 13 and raw[12]:
        flags, pos = raw[13], 14
        if flags & 0x40:
            _, pos = _varint(raw, pos)
        if flags & 0x80:
            _, pos = _varint(raw, pos)
        filters = []
        for _ in range((flags & 0x03) + 1):
            fid, pos = _varint(raw, pos)
            plen, pos = _varint(raw, pos)
            if fid is None or plen is None:
                break
            props = raw[pos:pos + plen]; pos += plen
            name = _XZ_FILTERS.get(fid, "unknown_filter")
            filters.append(name)
            if name.startswith("bcj_"):
                _leak(leaks, "xz_bcj_executable_filter", 1)
            if name == "lzma2" and props:
                census["xz_dict_size_code"] = props[0]
        census["xz_filters"] = filters
    return census


def _zstd_census(raw, leaks):
    """Frame walk only (no stdlib zstd before 3.14): skippable
    frames carry arbitrary user data every decoder skips, a
    dictionary ID fingerprints a shared dictionary, declared
    content size and concatenated frames ride in plain sight."""
    census = {"frames": 0, "skippable_frames": 0,
              "skippable_bytes": 0}
    pos = 0
    while pos + 4 <= len(raw):
        magic = raw[pos:pos + 4]
        if 0x50 <= magic[0] <= 0x5F and magic[1:] == b"\x2a\x4d\x18":
            if pos + 8 > len(raw):
                _leak(leaks, "zstd_truncated_frame", 3); break
            n = int.from_bytes(raw[pos + 4:pos + 8], "little")
            census["skippable_frames"] += 1
            census["skippable_bytes"] += n
            _leak(leaks, "zstd_skippable_frame_user_data", 3)
            pos += 8 + n
            if pos > len(raw):
                _leak(leaks, "zstd_truncated_frame", 3); break
            continue
        if magic != b"\x28\xb5\x2f\xfd":
            break
        if pos + 5 > len(raw):
            _leak(leaks, "zstd_truncated_frame", 3); break
        desc = raw[pos + 4]; p = pos + 5
        census["frames"] += 1
        if desc & 0x08:
            _leak(leaks, "zstd_reserved_bit_set", 3)
        single = desc & 0x20
        if not single:
            if p < len(raw):
                census["window_descriptor"] = raw[p]
            p += 1
        did = (0, 1, 2, 4)[desc & 0x03]
        if did and int.from_bytes(raw[p:p + did], "little"):
            census["dictionary_id_present"] = True
            _leak(leaks, "zstd_dictionary_id", 2)
        p += did
        fcs_flag = desc >> 6
        fcs = (1 if single else 0, 2, 4, 8)[fcs_flag]
        if fcs:
            val = int.from_bytes(raw[p:p + fcs], "little")
            census["declared_content_size"] = \
                val + 256 if fcs == 2 else val
            _leak(leaks, "zstd_content_size_declared", 1)
        p += fcs
        ok = True
        while True:  # data blocks: 3-byte header, last/type/size
            if p + 3 > len(raw):
                _leak(leaks, "zstd_truncated_frame", 3)
                ok = False; break
            hdr = int.from_bytes(raw[p:p + 3], "little"); p += 3
            last, btype, bsize = hdr & 1, (hdr >> 1) & 3, hdr >> 3
            if btype == 3:
                _leak(leaks, "zstd_reserved_block_type", 3)
                ok = False; break
            p += 1 if btype == 2 else bsize  # RLE stores 1 byte
            if p > len(raw):
                _leak(leaks, "zstd_truncated_frame", 3)
                ok = False; break
            if last:
                break
        if not ok:
            pos = len(raw); break
        if desc & 0x04:
            p += 4  # content checksum
        pos = p
    if census["frames"] > 1:
        _leak(leaks, "zstd_concatenated_frames", 2)
    if 0 < pos < len(raw) and any(raw[pos:]):
        census["trailing_bytes"] = len(raw) - pos
        _leak(leaks, "wrapper_trailing_bytes", 3)
    return census


def _unwrap(raw, make, next_magic):
    """Decompress concatenated streams under the cap; returns
    (data|None, stream_count, trailing_nonzero)."""
    out, pos, streams = bytearray(), 0, 0
    while pos < len(raw):
        d = make()
        try:
            chunk = d.decompress(raw[pos:], _GZIP_CAP + 1 - len(out))
        except Exception:
            return None, streams, False
        out += chunk
        if len(out) > _GZIP_CAP or not d.eof:
            return None, streams, False
        streams += 1
        rest = d.unused_data
        if not rest:
            return bytes(out), streams, False
        pos = len(raw) - len(rest)
        if streams > 64:
            return None, streams, False
        # xz stream padding: zero bytes to a multiple of 4
        pad = 0
        while pad < len(rest) and rest[pad] == 0 and pad < 4:
            pad += 1
        if pad and pad < len(rest):
            pos += pad; rest = rest[pad:]
        elif pad == len(rest):
            return bytes(out), streams, False
        # trailing junk that starts no new stream is named, kept out
        if not next_magic(rest):
            return bytes(out), streams, any(rest)
    return bytes(out), streams, False


def _load(path):
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        raw = f.read()
    wrapper, winfo = None, {}
    if raw[:2] == b"\x1f\x8b":
        wrapper = "gzip"
        try:
            data = gzip.decompress(raw) if len(raw) <= _GZIP_CAP \
                else None
        except OSError:
            data = None
        if data is not None and len(data) > _GZIP_CAP:
            data = None
    elif raw[:6] == b"\xfd7zXZ\x00":
        wrapper = "xz"
        data, streams, trailing = _unwrap(
            raw, lambda: lzma.LZMADecompressor(
                format=lzma.FORMAT_XZ),
            lambda r: r[:6] == b"\xfd7zXZ\x00") \
            if len(raw) <= _GZIP_CAP else (None, 0, False)
        winfo = {"streams": streams, "trailing_nonzero": trailing}
    elif raw[:3] == b"BZh" and raw[3:4].isdigit():
        wrapper = "bzip2"
        data, streams, trailing = _unwrap(
            raw, bz2.BZ2Decompressor,
            lambda r: r[:3] == b"BZh" and r[3:4].isdigit()) \
            if len(raw) <= _GZIP_CAP else (None, 0, False)
        winfo = {"streams": streams, "trailing_nonzero": trailing,
                 "block_size_100k": int(raw[3:4])}
    elif raw[:4] == b"\x28\xb5\x2f\xfd" or (
            len(raw) > 3 and 0x50 <= raw[0] <= 0x5F
            and raw[1:4] == b"\x2a\x4d\x18"):
        wrapper, data = "zstd", None  # frame census, inner unread
    else:
        data = raw
    return raw, data, wrapper, size, winfo


def tar_facts(path):
    """TAR-family container facts, zero models, nothing extracted.

    Presence-only leak census (owner names, uid/gid, pax atime/
    ctime/comment/xattr keys, GNU longname/sparse/volume, link
    targets, device nodes, setuid, sensitive/traversal/duplicate
    names, junk, appended bytes, gzip header name/mtime), one
    share_gate. Names/values never echoed."""
    raw, data, wrapper, size, winfo = _load(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    leaks, census = {}, {}
    if wrapper == "gzip":
        # gzip header: FLG bit3 = original filename, MTIME at 4..8
        if len(raw) > 10 and raw[3] & 0x08:
            _leak(leaks, "gzip_original_filename", 2)
        if len(raw) > 10 and int.from_bytes(raw[4:8], "little"):
            _leak(leaks, "gzip_header_mtime", 1)
    if wrapper in ("xz", "bzip2"):
        census["wrapper"] = winfo
        if wrapper == "xz":
            census["wrapper"].update(_xz_census(raw, leaks))
        if winfo.get("streams", 0) > 1:
            _leak(leaks, "wrapper_concatenated_streams", 2)
        if winfo.get("trailing_nonzero"):
            _leak(leaks, "wrapper_trailing_bytes", 3)
    if wrapper == "zstd":
        census["wrapper"] = _zstd_census(raw, leaks)
        _leak(leaks, "zstd_inner_not_censused", 2)
        rank = max(leaks.values(), default=0)
        return {"format": "compressed_wrapper", "size_bytes": size,
                "wrapper": wrapper, "metadata_census": census,
                "metadata_leaks": sorted(leaks,
                                         key=lambda k: -leaks[k]),
                "leak_rank": rank, "share_gate": _gate(rank),
                "boundary": "zstd frame census only -- no stdlib "
                            "zstd decoder here, inner TAR not "
                            "censused and never claimed clean; "
                            "decompress with a zstd tool and "
                            "re-run tar_facts on the result"}
    if wrapper and data is None:
        _leak(leaks, "wrapper_inner_unreadable_or_over_cap", 2)
        data = b""
    members, trailing_nonzero, truncated = _walk(data) if data \
        else ([], False, False)
    if not members and not truncated:
        return {"format": "unknown", "size_bytes": size,
                "wrapper": wrapper,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": sorted(leaks),
                "trailing_bytes": None,
                "boundary": "no valid TAR header block found; "
                            "nothing extracted or decoded"}
    if truncated:
        _leak(leaks, "truncated_or_bad_checksum", 3)
    if trailing_nonzero:
        _leak(leaks, "appended_bytes_after_end_blocks", 3)
    real = [m for m in members if m["type"] not in "xgLK"]
    names = [m["name"] for m in real]
    census["entries"] = len(real)
    census["payload_bytes_claimed"] = sum(m["size"] for m in real)
    census["dialects"] = sorted({m["magic"] for m in members})
    census["typeflags"] = sorted({m["type"] for m in members})
    census["extensions"] = sorted({
        os.path.splitext(n)[1].lower().lstrip(".")
        for n in names if not n.endswith("/") and "." in
        os.path.basename(n)})
    if len(set(names)) != len(names):
        _leak(leaks, "duplicate_entry_names", 3)
    pax_keys = set()
    for m in members:
        name, low = m["name"], m["name"].lower()
        base = os.path.basename(low.rstrip("/"))
        if m["type"] in "xg":
            _leak(leaks, "pax_global_header" if m["type"] == "g"
                  else "pax_extended_header", 1)
            if "paxheaders." in low:
                _leak(leaks, "pax_header_path_leaks_pid", 2)
            for key in _pax_keys(m["payload"]):
                pax_keys.add(key)
                if key.startswith(("SCHILY.xattr.", "security.")):
                    _leak(leaks, "extended_attributes_xattr", 3)
                elif key.startswith("SCHILY."):
                    _leak(leaks, "schily_vendor_records", 2)
                elif key in _PAX_KINDS:
                    kind, rank = _PAX_KINDS[key]
                    _leak(leaks, kind, rank)
                else:
                    _leak(leaks, "unknown_pax_records", 2)
            continue
        if m["type"] == "L":
            _leak(leaks, "gnu_longname_entry", 1)
            continue
        if m["type"] == "K":
            _leak(leaks, "gnu_longlink_entry", 1)
            continue
        if m["uname"] or m["gname"]:
            _leak(leaks, "owner_name_in_header", 3)
        if m["uid"] or m["gid"]:
            _leak(leaks, "numeric_uid_gid", 2)
        if m["mtime"]:
            _leak(leaks, "entry_mtimes", 1)
        if low.startswith("__macosx/") or base.startswith("._"):
            _leak(leaks, "appledouble_macosx_entry", 3)
        elif base in (".ds_store", "thumbs.db", "desktop.ini"):
            _leak(leaks, "os_junk_entry", 2)
        if name.startswith(("/", "\\")) or \
                (len(name) > 2 and name[1] == ":"):
            _leak(leaks, "absolute_path_entry", 3)
        if ".." in name.replace("\\", "/").split("/"):
            _leak(leaks, "traversal_path_entry", 3)
        if any(s in low for s in _SENSITIVE):
            _leak(leaks, "sensitive_named_entry", 4)
        if m["type"] == "2":
            _leak(leaks, "symlink_entry_link_target_visible", 3)
        elif m["type"] == "1":
            _leak(leaks, "hardlink_entry", 2)
        elif m["type"] in "34567":
            _leak(leaks, "device_fifo_node", 3)
        elif m["type"] == "V":
            _leak(leaks, "volume_header", 2)
        elif m["type"] == "S":
            _leak(leaks, "sparse_file_map", 2)
        elif m["type"] == "D":
            _leak(leaks, "gnu_dumpdir_listing", 3)
        if m["mode"] & 0o6000:
            _leak(leaks, "setuid_setgid_entry", 3)
        if m["mode"] & 0o002:
            _leak(leaks, "world_writable_entry", 2)
        if (m["devmajor"] or m["devminor"]) and m["type"] in "34":
            _leak(leaks, "device_numbers", 2)
    census["pax_keys"] = sorted(pax_keys)
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "tar", "size_bytes": size, "wrapper": wrapper,
        "extension_mismatch": bool(ext) and ext not in (
            "tar", "tgz", "gz", "xz", "bz2", "zst", "txz",
            "tbz2", "tbz") and not str(path).lower().endswith(
            (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst")),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": None,
        "trailing_kind": "nonzero_after_end_blocks"
                         if trailing_nonzero else None,
        "share_gate": _gate(rank),
        "boundary": "header/pax-key census only; entry contents "
                    "are not extracted, scanned or claimed clean "
                    "-- a clean tarball of dirty files still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _header(name, size, mode, typeflag):
    block = bytearray(_BLOCK)
    nb = name.encode("utf-8")
    if len(nb) > 100:
        # ustar prefix split at a slash
        for i in range(len(nb) - 1, 0, -1):
            if nb[i:i + 1] == b"/" and len(nb) - i - 1 <= 100 \
                    and i <= 155:
                block[345:345 + i] = nb[:i]
                block[0:len(nb) - i - 1] = nb[i + 1:]
                break
        else:
            raise ValueError(f"name cannot fit ustar: {name!r}")
    else:
        block[0:len(nb)] = nb
    for off, width, val in ((100, 8, mode), (108, 8, 0), (116, 8, 0),
                            (124, 12, size), (136, 12, 0)):
        block[off:off + width] = \
            ("%0*o\0" % (width - 1, val)).encode()
    block[156:157] = typeflag.encode()
    block[257:265] = b"ustar\0" + b"00"
    block[148:156] = b"        "
    block[148:156] = ("%06o\0 " % sum(block)).encode()
    return bytes(block)


def strip_tar_metadata(path, output_path):
    """Rebuild plain ustar without creator leaks; payloads proven.

    Drops pax/GNU/junk entries, blanks uname/gname, zeroes uid/gid/
    mtime, normalises modes, drops appended bytes. Refuses symlink/
    hardlink/device/sparse/duplicate/traversal archives and names
    ustar cannot hold. Output is uncompressed .tar even for .tgz
    input (named in the receipt)."""
    _raw, data, wrapper, _size, _winfo = _load(path)
    if wrapper == "zstd":
        raise ValueError("zstd inner cannot be read here (no "
                         "stdlib decoder); decompress first, "
                         "then strip the plain TAR")
    if data is None:
        raise ValueError("wrapper inner unreadable or over the "
                         "decompression cap; refusing")
    members, _trailing, truncated = _walk(data)
    if not members or truncated:
        raise ValueError("no valid TAR members or truncated archive")
    real = [m for m in members if m["type"] not in "xgLK"]
    names = [m["name"] for m in real]
    if len(set(names)) != len(names):
        raise ValueError("duplicate entry names; refusing")
    kept, dropped, hashes = [], 0, {}
    out = bytearray()
    for m in real:
        if _is_junk(m["name"]):
            dropped += 1
            continue
        if m["type"] not in "05":
            raise ValueError(
                f"entry type {m['type']!r} (link/device/sparse/"
                "volume) cannot be rebuilt safely; refusing")
        if m["name"].startswith(("/", "\\")) or \
                ".." in m["name"].replace("\\", "/").split("/"):
            raise ValueError("absolute/traversal entry name; refusing")
        is_dir = m["type"] == "5" or m["name"].endswith("/")
        payload = b"" if is_dir else m["payload"]
        if len(payload) != (0 if is_dir else m["size"]):
            raise ValueError("truncated payload; refusing")
        mode = 0o755 if is_dir or m["mode"] & 0o111 else 0o644
        out += _header(m["name"], len(payload), mode,
                       "5" if is_dir else "0")
        out += payload
        out += b"\0" * ((-len(payload)) % _BLOCK)
        kept.append(m["name"])
        hashes[m["name"]] = hashlib.sha256(payload).hexdigest()
    out += b"\0" * (2 * _BLOCK)
    with open(output_path, "wb") as f:
        f.write(out)
    # Proof: re-walk the output, payload hashes must match.
    check, _t, trunc = _walk(bytes(out))
    identical = not trunc and all(
        hashlib.sha256(c["payload"]).hexdigest() == hashes[c["name"]]
        for c in check if c["name"] in hashes) \
        and len(check) == len(kept)
    sensitive = any(any(s in n.lower() for s in _SENSITIVE)
                    for n in kept)
    warnings = []
    if sensitive:
        warnings.append("sensitive-named entry kept (names are "
                        "never renamed); rename or remove it "
                        "before sharing")
    if wrapper:
        warnings.append(f"{wrapper} wrapper dropped; output is "
                        "plain .tar (re-compress if needed)")
    warnings.append("entry contents are identical, not cleaned; "
                    "run the per-file mirrors on contents")
    return {
        "verdict": "inspect_output" if sensitive else "stripped",
        "entries_kept": len(kept), "entries_dropped": dropped,
        "payload_identical": identical,
        "output_facts": tar_facts(output_path),
        "warnings": warnings,
    }
