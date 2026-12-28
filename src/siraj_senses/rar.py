"""RAR container mirror: -p hides contents, not inventory.

A RAR archive is a chain of headers anyone can walk without the
password. File-data encryption (-p) encrypts the data areas only:
every name, size, mtime, attribute and extra record stays in
plain sight -- including the records people forget exist. The
main header can carry the archive's original name and creation
time. File extra records carry a BLAKE2sp hash of the unpacked
data (a fingerprint that confirms a known file; untweaked under
encryption it fingerprints the plaintext), creation/access times
at nanosecond precision, old-version markers (the archive keeps
superseded copies), redirection targets (symlink/hardlink/
junction), and the Unix owner record: user and group NAMES in
plain text. Service headers carry the archive comment (free
text), quick-open cached copies of the headers, a recovery
record that can reconstruct damaged bytes, NTFS ACLs (owner
SIDs) and alternate data streams (Zone.Identifier says the file
came from the internet). Only header encryption (-hp, RAR5
encryption header / RAR4 main flag) hides the inventory, and
that state is named not-censused, never clean. Bytes after the
end header and a self-extracting prefix survive every listing.

rar_facts() walks RAR5 and RAR4 headers manually, presence-only:
names classified by category, never echoed; owner names, comment
text, times, SIDs and stream contents never echoed; nothing
extracted. strip_rar_metadata() rebuilds the header chain
dropping original-name/creation metadata, comments, quick-open,
recovery, ACL and alternate-stream service headers, owner/time/
hash extra records, mtimes and appended/prefix bytes, header
CRCs recomputed, file data areas SHA-256 proven identical,
facts re-run on the output. Header-encrypted archives and
unknown records/blocks are refused honestly; entry names,
redirections, old-version entries and encryption records are
kept (removing them breaks the archive), so they stay named
warnings.
"""
import hashlib
import os
import struct
import zlib

_SIG5 = b"Rar!\x1a\x07\x01\x00"
_SIG4 = b"Rar!\x1a\x07\x00"
_SENSITIVE = (".ssh/", "id_rsa", "id_ed25519", ".env", ".aws/",
              ".gnupg/", "credentials", ".pem", ".key", ".p12",
              "wallet", "seed phrase", "password")
_JUNK = {".ds_store", "thumbs.db", "desktop.ini"}
_SERVICES = {"CMT": ("archive_comment", 3),
             "QO": ("quick_open_cached_headers", 2),
             "RR": ("recovery_record", 1),
             "ACL": ("ntfs_acl_sids", 3),
             "STM": ("ntfs_alternate_data_stream", 3)}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


def _vint(data, pos):
    value, shift = 0, 0
    while True:
        if pos >= len(data) or shift > 63:
            raise ValueError("truncated vint")
        b = data[pos]
        pos += 1
        value |= (b & 0x7F) << shift
        if not b & 0x80:
            return value, pos
        shift += 7


def _vint_bytes(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        out.append(b | (0x80 if v else 0))
        if not v:
            return bytes(out)


def _classify_names(names, leaks, census):
    if names:
        census["extensions"] = sorted({
            os.path.splitext(n)[1].lower().lstrip(".")
            for n in names if "." in os.path.basename(
                n.replace("\\", "/"))})
        if len(set(names)) != len(names):
            _leak(leaks, "duplicate_entry_names", 3)
        lower = [n.lower() for n in names]
        if len(set(lower)) != len(lower) and \
                len(set(names)) == len(names):
            _leak(leaks, "case_colliding_entry_names", 2)
    for name in names:
        norm = name.lower().replace("\\", "/")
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


def _attrs_leaks(attrs, host_unix, leaks, census):
    if host_unix:
        census["unix_mode_entries"] = \
            census.get("unix_mode_entries", 0) + 1
        if (attrs & 0o170000) == 0o120000:
            _leak(leaks, "symlink_entry", 3)
        if attrs & 0o6000:
            _leak(leaks, "setuid_setgid_entry", 3)
        if attrs & 0o002:
            _leak(leaks, "world_writable_entry", 2)
        if attrs & 0o111:
            _leak(leaks, "executable_entry", 1)
    else:
        if attrs & 0x02:
            _leak(leaks, "hidden_attribute", 2)
        if attrs & 0x04:
            _leak(leaks, "system_attribute", 2)
        if attrs & 0x0400:
            _leak(leaks, "reparse_point_attribute", 2)


def _extra_records(extra):
    """Yield (type, body) from a RAR5 extra area."""
    pos = 0
    while pos < len(extra):
        size, pos = _vint(extra, pos)
        end = pos + size
        if size < 1 or end > len(extra):
            raise ValueError("extra record overruns header")
        rtype, body_at = _vint(extra, pos)
        yield rtype, extra[body_at:end]
        pos = end


def _walk5(data, leaks, census):
    """Walk RAR5 headers. Returns (blocks, names, trailing).

    Each block: dict with type/flags/fields/extra/data spans so
    strip can rebuild without re-parsing."""
    blocks, names = [], []
    pos = census["prefix_bytes"] + len(_SIG5)
    census["format_version"] = 5
    while pos < len(data):
        start = pos
        if pos + 5 > len(data):
            _leak(leaks, "header_truncated", 3)
            return blocks, names, len(data) - pos
        crc_stored = struct.unpack_from("<I", data, pos)[0]
        try:
            hsize, body_at = _vint(data, pos + 4)
        except ValueError:
            _leak(leaks, "header_unparseable", 3)
            return blocks, names, len(data) - pos
        head_end = body_at + hsize
        if head_end > len(data):
            _leak(leaks, "header_truncated", 3)
            return blocks, names, 0
        if zlib.crc32(data[pos + 4:head_end]) & 0xFFFFFFFF \
                != crc_stored:
            _leak(leaks, "header_crc_mismatch", 3)
        try:
            htype, p = _vint(data, body_at)
            hflags, p = _vint(data, p)
            extra_size = data_size = 0
            if hflags & 0x01:
                extra_size, p = _vint(data, p)
            if hflags & 0x02:
                data_size, p = _vint(data, p)
        except ValueError:
            _leak(leaks, "header_unparseable", 3)
            return blocks, names, len(data) - pos
        extra = data[head_end - extra_size:head_end] \
            if extra_size else b""
        if extra_size > head_end - p:
            _leak(leaks, "header_unparseable", 3)
            return blocks, names, len(data) - pos
        fields = data[p:head_end - extra_size]
        data_at = head_end
        if data_at + data_size > len(data):
            _leak(leaks, "data_area_truncated", 3)
            data_size = max(len(data) - data_at, 0)
        block = {"type": htype, "hflags": hflags, "fields": fields,
                 "extra": extra, "data": data[data_at:
                                              data_at + data_size],
                 "start": start}
        blocks.append(block)
        pos = data_at + data_size
        if hflags & 0x18:
            _leak(leaks, "split_across_volumes", 1)
        try:
            if htype == 1:
                _main5(block, leaks, census)
            elif htype == 4:
                _leak(leaks, "header_encrypted_not_censused", 2)
                census["header_encrypted"] = True
                return blocks, names, len(data) - pos
            elif htype in (2, 3):
                name = _file5(block, leaks, census)
                if htype == 2 and name is not None:
                    names.append(name)
            elif htype == 5:
                eflags, _ = _vint(fields, 0)
                if eflags & 0x01:
                    _leak(leaks, "volume_not_last", 1)
                census["end_header"] = True
                return blocks, names, len(data) - pos
            else:
                _leak(leaks, "unknown_header_type", 2)
                block["unknown"] = True
        except ValueError:
            _leak(leaks, "header_fields_unparseable", 3)
            block["unknown"] = True
    _leak(leaks, "missing_end_header", 2)
    return blocks, names, 0


def _main5(block, leaks, census):
    aflags, p = _vint(block["fields"], 0)
    block["archive_flags"] = aflags
    block["main_rest"] = block["fields"][p:]
    if aflags & 0x01:
        _leak(leaks, "multi_volume_set", 1)
    if aflags & 0x04:
        _leak(leaks, "solid_archive", 1)
    if aflags & 0x10:
        _leak(leaks, "locked_archive", 1)
    for rtype, body in _extra_records(block["extra"]):
        if rtype == 1:
            _leak(leaks, "locator_record", 1)
        elif rtype == 2:
            mflags, q = _vint(body, 0)
            if mflags & 0x01:
                nlen, q = _vint(body, q)
                if any(body[q:q + nlen]):
                    _leak(leaks, "original_archive_name", 3)
            if mflags & 0x02:
                _leak(leaks, "archive_creation_time", 2)
        else:
            _leak(leaks, "unknown_main_extra_record", 2)
            block["unknown"] = True


def _file5(block, leaks, census):
    f = block["fields"]
    fflags, p = _vint(f, 0)
    unpacked, p = _vint(f, p)
    attrs, p = _vint(f, p)
    mtime = None
    if fflags & 0x02:
        mtime = f[p:p + 4]
        p += 4
    crc = None
    if fflags & 0x04:
        crc = f[p:p + 4]
        p += 4
    comp, p = _vint(f, p)
    host, p = _vint(f, p)
    nlen, p = _vint(f, p)
    name = f[p:p + nlen].decode("utf-8", "replace")
    block.update({"fflags": fflags, "unpacked": unpacked,
                  "attrs": attrs, "mtime": mtime, "crc": crc,
                  "comp": comp, "host": host, "name": name,
                  "name_raw": f[p:p + nlen]})
    service = block["type"] == 3
    if service:
        kind, rank = _SERVICES.get(name, ("unknown_service_header", 2))
        _leak(leaks, kind, rank)
        census.setdefault("service_headers", []).append(name)
        if name not in _SERVICES:
            block["unknown"] = True
    else:
        census["entries"] = census.get("entries", 0) + 1
        if fflags & 0x01:
            census["directories"] = census.get("directories", 0) + 1
        census["uncompressed_bytes_claimed"] = \
            census.get("uncompressed_bytes_claimed", 0) + unpacked
        if mtime is not None:
            _leak(leaks, "modification_times", 1)
        _attrs_leaks(attrs, host == 1, leaks, census)
        if comp & 0x40:
            _leak(leaks, "solid_file_dictionary", 1)
        census.setdefault("host_os", set()).add(
            "unix" if host == 1 else "windows")
        census.setdefault("methods", set()).add((comp >> 7) & 0x7)
    encrypted = tweaked = hashed = False
    for rtype, body in _extra_records(block["extra"]):
        if rtype == 1:
            encrypted = True
            _v, q = _vint(body, 0)
            eflags, q = _vint(body, q)
            tweaked = bool(eflags & 0x02)
            if eflags & 0x01:
                _leak(leaks, "password_check_value", 1)
        elif rtype == 2:
            hashed = True
            _leak(leaks, "blake2sp_content_hash", 1)
        elif rtype == 3:
            tflags, _q = _vint(body, 0)
            if tflags & 0x0C:
                _leak(leaks, "creation_access_times", 2)
            if tflags & 0x10:
                _leak(leaks, "nanosecond_timestamps", 1)
            elif tflags & 0x02:
                _leak(leaks, "high_precision_mtime", 1)
        elif rtype == 4:
            _leak(leaks, "old_file_versions_kept", 3)
        elif rtype == 5:
            rkind, q = _vint(body, 0)
            _rf, q = _vint(body, q)
            tlen, q = _vint(body, q)
            target = body[q:q + tlen].decode("utf-8", "replace")
            _leak(leaks, {1: "symlink_redirection",
                          2: "symlink_redirection",
                          3: "junction_redirection",
                          4: "hardlink_redirection",
                          5: "file_copy_redirection"}.get(
                              rkind, "redirection_record"), 3)
            if target.startswith(("/", "\\")) or \
                    (len(target) > 2 and target[1] == ":"):
                _leak(leaks, "absolute_redirection_target", 3)
            if any(s in target.lower().replace("\\", "/")
                   for s in _SENSITIVE):
                _leak(leaks, "sensitive_redirection_target", 4)
        elif rtype == 6:
            oflags, _q = _vint(body, 0)
            if oflags & 0x03:
                _leak(leaks, "unix_owner_names", 4)
            if oflags & 0x0C:
                _leak(leaks, "unix_owner_ids", 2)
        elif rtype == 7:
            if name == "STM":
                stream = body.decode("utf-8", "replace")
                if "zone.identifier" in stream.lower():
                    _leak(leaks, "zone_identifier_stream", 2)
        else:
            _leak(leaks, "unknown_extra_record", 2)
            block["unknown"] = True
    if encrypted and not service:
        _leak(leaks, "encrypted_contents_names_still_visible", 2)
        if not tweaked and (hashed or crc is not None):
            _leak(leaks, "untweaked_plaintext_checksum", 3)
    block["encrypted"] = encrypted
    return name


def _walk4(data, leaks, census):
    blocks, names = [], []
    pos = census["prefix_bytes"] + len(_SIG4)
    census["format_version"] = 4
    while pos + 7 <= len(data):
        start = pos
        crc_stored, htype, hflags, hsize = struct.unpack_from(
            "<HBHH", data, pos)
        if hsize < 7 or pos + hsize > len(data):
            _leak(leaks, "header_truncated", 3)
            return blocks, names, len(data) - pos
        header = data[pos:pos + hsize]
        if zlib.crc32(header[2:]) & 0xFFFF != crc_stored:
            _leak(leaks, "header_crc_mismatch", 3)
        add = struct.unpack_from("<I", data, pos + 7)[0] \
            if hflags & 0x8000 and hsize >= 11 else 0
        block = {"type": htype, "hflags": hflags, "header": header,
                 "data": data[pos + hsize:pos + hsize + add],
                 "start": start}
        if pos + hsize + add > len(data):
            _leak(leaks, "data_area_truncated", 3)
            block["data"] = data[pos + hsize:]
        blocks.append(block)
        pos = pos + hsize + len(block["data"])
        if htype == 0x73:
            if hflags & 0x0002:
                _leak(leaks, "archive_comment", 3)
            if hflags & 0x0004:
                _leak(leaks, "locked_archive", 1)
            if hflags & 0x0008:
                _leak(leaks, "solid_archive", 1)
            if hflags & 0x0020:
                _leak(leaks, "authenticity_information", 2)
            if hflags & 0x0040:
                _leak(leaks, "recovery_record", 1)
            if hflags & 0x0001:
                _leak(leaks, "multi_volume_set", 1)
            if hflags & 0x0080:
                _leak(leaks, "header_encrypted_not_censused", 2)
                census["header_encrypted"] = True
                return blocks, names, len(data) - pos
        elif htype == 0x74:
            name = _file4(block, leaks, census)
            if name is not None:
                names.append(name)
        elif htype == 0x75:
            _leak(leaks, "archive_comment", 3)
        elif htype == 0x76:
            _leak(leaks, "authenticity_information", 2)
        elif htype in (0x77, 0x7A):
            _leak(leaks, "subblock_record", 2)
        elif htype == 0x78:
            _leak(leaks, "recovery_record", 1)
        elif htype == 0x79:
            _leak(leaks, "archive_signature_block", 2)
        elif htype == 0x7B:
            census["end_header"] = True
            return blocks, names, len(data) - pos
        else:
            _leak(leaks, "unknown_header_type", 2)
            block["unknown"] = True
    if pos < len(data):
        _leak(leaks, "missing_end_header", 2)
    return blocks, names, max(len(data) - pos, 0)


def _file4(block, leaks, census):
    h = block["header"]
    if len(h) < 36:
        _leak(leaks, "header_fields_unparseable", 3)
        block["unknown"] = True
        return None
    pack, unpacked = struct.unpack_from("<II", h, 11)
    host = h[19]
    method = h[29]
    nlen = struct.unpack_from("<H", h, 30)[0]
    attrs = struct.unpack_from("<I", h, 32)[0]
    p = 36
    if block["hflags"] & 0x0100:
        hi_pack, hi_unp = struct.unpack_from("<II", h, p)
        pack |= hi_pack << 32
        unpacked |= hi_unp << 32
        p += 8
    raw_name = h[p:p + nlen]
    p += nlen
    if block["hflags"] & 0x0200 and b"\x00" in raw_name:
        name = raw_name.split(b"\x00")[0].decode("utf-8", "replace")
        _leak(leaks, "unicode_name_encoding", 1)
    else:
        name = raw_name.decode("utf-8", "replace")
    block.update({"name": name, "host": host, "attrs": attrs,
                  "name_end": p})
    census["entries"] = census.get("entries", 0) + 1
    census["uncompressed_bytes_claimed"] = \
        census.get("uncompressed_bytes_claimed", 0) + unpacked
    census.setdefault("host_os", set()).add(
        {0: "msdos", 1: "os2", 2: "windows", 3: "unix",
         4: "macos", 5: "beos"}.get(host, "other"))
    census.setdefault("methods", set()).add(method - 0x30
                                            if method >= 0x30
                                            else method)
    _leak(leaks, "modification_times", 1)
    _attrs_leaks(attrs, host == 3, leaks, census)
    if block["hflags"] & 0x0004:
        _leak(leaks, "encrypted_contents_names_still_visible", 2)
        block["encrypted"] = True
    if block["hflags"] & 0x0010:
        _leak(leaks, "solid_file_dictionary", 1)
    if block["hflags"] & 0x0003:
        _leak(leaks, "split_across_volumes", 1)
    if block["hflags"] & 0x0400:
        _leak(leaks, "encryption_salt_present", 1)
    if block["hflags"] & 0x0800:
        _leak(leaks, "old_file_versions_kept", 3)
    if block["hflags"] & 0x1000:
        _leak(leaks, "creation_access_times", 2)
    if (block["hflags"] & 0x00E0) == 0x00E0:
        census["directories"] = census.get("directories", 0) + 1
    return name


def _load(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        return size, f.read()


def _parse(data, leaks, census):
    at5 = data.find(_SIG5, 0, 1024 * 1024)
    at4 = data.find(_SIG4, 0, 1024 * 1024)
    if at5 >= 0 and (at4 < 0 or at5 <= at4):
        census["prefix_bytes"] = at5
        blocks, names, trailing = _walk5(data, leaks, census)
    elif at4 >= 0:
        census["prefix_bytes"] = at4
        blocks, names, trailing = _walk4(data, leaks, census)
    else:
        return None, [], None
    if census["prefix_bytes"]:
        _leak(leaks, "sfx_executable_prefix", 2)
    if trailing > 0 and census.get("end_header"):
        _leak(leaks, "appended_bytes_after_end_header",
              3 if trailing >= 64 else 2)
    return blocks, names, trailing


def rar_facts(path):
    """RAR container facts, zero models, nothing extracted.

    Presence-only census (header encryption vs names-visible,
    original archive name/creation time, comment, Unix owner
    names/ids, creation/access/nanosecond times, BLAKE2sp
    content hash, old versions, redirections, ACL/ADS service
    headers, quick-open/recovery, SFX prefix, appended bytes),
    one share_gate. Names, owner names, comment text, times and
    SIDs never echoed."""
    size, data = _load(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    leaks, census = {}, {}
    blocks, names, trailing = _parse(data, leaks, census)
    if blocks is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no RAR signature in first 1 MB; "
                            "nothing extracted or decoded"}
    _classify_names(names, leaks, census)
    for key in ("host_os", "methods"):
        if key in census:
            census[key] = sorted(census[key])
    if "service_headers" in census:
        census["service_headers"] = sorted(
            set(census["service_headers"]))
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "rar", "size_bytes": size,
        "extension_mismatch": bool(ext) and ext not in ("rar",),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": trailing,
        "trailing_kind": "appended_after_end_header"
        if trailing and census.get("end_header") else None,
        "share_gate": _gate(rank),
        "boundary": "header census only; entry contents are not "
                    "extracted, scanned or claimed clean -- a "
                    "clean archive of dirty files still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _header5(htype, hflags, fields, extra, data):
    body = _vint_bytes(htype)
    flags = hflags & ~0x03
    if extra:
        flags |= 0x01
    if data:
        flags |= 0x02
    body += _vint_bytes(flags)
    if extra:
        body += _vint_bytes(len(extra))
    if data:
        body += _vint_bytes(len(data))
    body += fields + extra
    sized = _vint_bytes(len(body)) + body
    crc = zlib.crc32(sized) & 0xFFFFFFFF
    return struct.pack("<I", crc) + sized + data


def _strip5(blocks, dropped, warnings):
    out = bytearray(_SIG5)
    payload = bytearray()
    for block in blocks:
        if block.get("unknown"):
            raise ValueError("unknown header/record present; "
                             "nothing written")
        htype = block["type"]
        if htype == 4:
            raise ValueError("header-encrypted archive; "
                             "nothing written")
        if htype == 1:
            aflags = block.get("archive_flags", 0) & ~0x18
            if block["extra"]:
                dropped.append("main_extra_records")
            out += _header5(1, block["hflags"],
                            _vint_bytes(aflags) + block.get("main_rest", b""),
                            b"", b"")
        elif htype == 3:
            dropped.append("service_" + block["name"].lower())
            if block["name"] == "STM":
                warnings.append(
                    "alternate data stream dropped: its content "
                    "is not in the output archive")
            continue
        elif htype == 2:
            keep_extra = bytearray()
            for rtype, body in _extra_records(block["extra"]):
                if rtype in (1, 5):
                    keep_extra += _vint_bytes(
                        len(_vint_bytes(rtype)) + len(body))
                    keep_extra += _vint_bytes(rtype) + body
                else:
                    dropped.append({2: "blake2sp_hash",
                                    3: "file_times",
                                    4: "version_record",
                                    6: "unix_owner",
                                    7: "service_data"}.get(
                                        rtype, "extra_record"))
            attrs = block["attrs"]
            if block["host"] == 1:
                attrs = (attrs & 0o170000) | (attrs & 0o777 & ~0o002)
            else:
                attrs = 0
            fflags = block["fflags"] & ~0x02
            fields = _vint_bytes(fflags)
            fields += _vint_bytes(block["unpacked"])
            fields += _vint_bytes(attrs)
            if block["crc"] is not None:
                fields += block["crc"]
            fields += _vint_bytes(block["comp"])
            fields += _vint_bytes(block["host"])
            name_b = block["name_raw"]
            fields += _vint_bytes(len(name_b)) + name_b
            if block["mtime"] is not None:
                dropped.append("modification_times")
            out += _header5(2, block["hflags"], fields,
                            bytes(keep_extra), block["data"])
            payload += block["data"]
        elif htype == 5:
            out += _header5(5, block["hflags"], block["fields"],
                            b"", b"")
    return bytes(out), bytes(payload)


def _strip4(blocks, dropped, warnings):
    out = bytearray(_SIG4)
    payload = bytearray()
    for block in blocks:
        if block.get("unknown"):
            raise ValueError("unknown block present; "
                             "nothing written")
        htype, h = block["type"], block["header"]
        if htype == 0x73:
            if block["hflags"] & 0x0080:
                raise ValueError("header-encrypted archive; "
                                 "nothing written")
            flags = block["hflags"] & ~0x0066
            body = bytes([0x73]) + struct.pack("<HH", flags, 13) \
                + h[7:13].ljust(6, b"\x00")
            crc = zlib.crc32(body) & 0xFFFF
            out += struct.pack("<H", crc) + body
        elif htype == 0x74:
            flags = block["hflags"] & ~0x1000
            if block["hflags"] & 0x1000:
                dropped.append("extended_times")
            head = bytearray(h[:block["name_end"]])
            if block["hflags"] & 0x0400:
                head += h[block["name_end"]:block["name_end"] + 8]
            struct.pack_into("<H", head, 3, flags)
            struct.pack_into("<H", head, 5, len(head))
            struct.pack_into("<I", head, 24, 0)  # DOS mtime zeroed
            if block["host"] != 3:
                struct.pack_into("<I", head, 32, 0)
            else:
                attrs = block["attrs"]
                struct.pack_into(
                    "<I", head, 32,
                    (attrs & 0o170000) | (attrs & 0o777 & ~0o002))
            dropped.append("modification_times")
            crc = zlib.crc32(bytes(head[2:])) & 0xFFFF
            struct.pack_into("<H", head, 0, crc)
            out += head + block["data"]
            payload += block["data"]
        elif htype == 0x7B:
            out += h
        else:
            dropped.append({0x75: "archive_comment",
                            0x76: "authenticity_information",
                            0x77: "subblock", 0x7A: "subblock",
                            0x78: "recovery_record",
                            0x79: "signature_block"}.get(
                                htype, "service_block"))
    return bytes(out), bytes(payload)


def strip_rar_metadata(path, output_path):
    """Rebuild a RAR without header-level leaks.

    Drops original archive name/creation metadata, comment,
    quick-open, recovery, ACL and alternate-stream service
    headers, Unix owner/time/hash extra records, mtimes,
    SFX prefix and appended bytes; header CRCs recomputed,
    file data areas SHA-256 proven identical, rar_facts re-run
    on the output. Header-encrypted archives and unknown
    records refused; names, redirections, old-version entries
    and encryption records kept, so they stay named warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = rar_facts(path)
    if before["format"] != "rar":
        raise ValueError("not a RAR archive by signature; "
                         "nothing written")
    _, data = _load(path)
    leaks, census = {}, {}
    blocks, _names, _trailing = _parse(data, leaks, census)
    dropped, warnings = [], []
    if census["prefix_bytes"]:
        dropped.append("sfx_prefix")
    if _trailing and census.get("end_header"):
        dropped.append("appended_bytes")
    if census["format_version"] == 5:
        out, payload = _strip5(blocks, dropped, warnings)
    else:
        out, payload = _strip4(blocks, dropped, warnings)
    with open(output_path, "wb") as f:
        f.write(out)
    _, out_data = _load(output_path)
    leaks2, census2 = {}, {}
    blocks2, _n2, _t2 = _parse(out_data, leaks2, census2)
    payload2 = b"".join(b["data"] for b in blocks2
                         if b["type"] in (2, 0x74))
    identical = hashlib.sha256(payload).digest() == \
        hashlib.sha256(payload2).digest()
    before_leaks = set(before["metadata_leaks"])
    if "sensitive_named_entry" in before_leaks:
        warnings.append("sensitive-named entries kept by name "
                        "(renaming would break the archive) -- "
                        "inspect before sharing")
    if "encrypted_contents_names_still_visible" in before_leaks:
        warnings.append("contents encrypted but names still "
                        "visible without the password")
    if "old_file_versions_kept" in before_leaks:
        warnings.append("old-version entries kept: superseded "
                        "copies still in the archive")
    if any("redirection" in k for k in before_leaks):
        warnings.append("redirection entries kept with targets "
                        "-- inspect before sharing")
    warnings.append("entry contents are byte-identical, not "
                    "cleaned: strip each file before archiving")
    after = rar_facts(output_path)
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
