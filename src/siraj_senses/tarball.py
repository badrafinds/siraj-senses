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

tar_facts() walks 512-byte blocks manually (gzip inner censused
under a decompression cap), presence-only: member names, owner
names, link targets, pax values and times are never echoed, only
leak kinds and pax KEY names. Nothing is extracted.
strip_tar_metadata() rebuilds plain ustar: uname/gname blank,
uid/gid/mtime zero, modes normalised, pax/GNU/junk entries dropped,
payloads SHA-256 proven identical, tar_facts re-run on the output.
Symlink/hardlink/device/sparse/duplicate/traversal archives and
names that cannot fit ustar are refused honestly; entry names are
kept, so a sensitive name stays a named warning.
"""
import gzip
import hashlib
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


def _load(path):
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        raw = f.read()
    wrapper = None
    if raw[:2] == b"\x1f\x8b":
        wrapper = "gzip"
        try:
            data = gzip.decompress(raw[:_GZIP_CAP + 1]) \
                if len(raw) <= _GZIP_CAP else None
        except OSError:
            data = None
        if data is not None and len(data) > _GZIP_CAP:
            data = None
    else:
        data = raw
    return raw, data, wrapper, size


def tar_facts(path):
    """TAR-family container facts, zero models, nothing extracted.

    Presence-only leak census (owner names, uid/gid, pax atime/
    ctime/comment/xattr keys, GNU longname/sparse/volume, link
    targets, device nodes, setuid, sensitive/traversal/duplicate
    names, junk, appended bytes, gzip header name/mtime), one
    share_gate. Names/values never echoed."""
    raw, data, wrapper, size = _load(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    leaks, census = {}, {}
    if wrapper == "gzip":
        # gzip header: FLG bit3 = original filename, MTIME at 4..8
        if len(raw) > 10 and raw[3] & 0x08:
            _leak(leaks, "gzip_original_filename", 2)
        if len(raw) > 10 and int.from_bytes(raw[4:8], "little"):
            _leak(leaks, "gzip_header_mtime", 1)
        if data is None:
            _leak(leaks, "gzip_inner_unreadable_or_over_cap", 2)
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
            "tar", "tgz", "gz") and not str(path).lower().endswith(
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
    _raw, data, wrapper, _size = _load(path)
    if data is None:
        raise ValueError("gzip inner unreadable or over the "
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
        warnings.append("gzip wrapper dropped; output is plain "
                         ".tar (re-compress if needed)")
    warnings.append("entry contents are identical, not cleaned; "
                    "run the per-file mirrors on contents")
    return {
        "verdict": "inspect_output" if sensitive else "stripped",
        "entries_kept": len(kept), "entries_dropped": dropped,
        "payload_identical": identical,
        "output_facts": tar_facts(output_path),
        "warnings": warnings,
    }
