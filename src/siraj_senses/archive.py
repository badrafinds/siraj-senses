"""Archive container mirror: the ZIP you share re-leaks what the
strippers removed.

Every other mirror cleans one file; then the cleaned files are
zipped for sharing and the archive itself talks. The central
directory is never compressed (and never encrypted): entry names,
sizes, folder structure and timestamps are readable without
extracting -- or decrypting -- a single byte, so "password
protected" hides contents, not the inventory. Extra fields carry
the creator's numeric Unix uid/gid (0x7875/0x7855/0x5855), NTFS
creation/access times (0x000a) and extended timestamps (0x5455);
the plain DOS modification time has no timezone, so DOS-local
beside UT-UTC lets a reader infer the creator's UTC offset.
Archive and per-entry comments ride along unseen. macOS Finder
adds __MACOSX/._ AppleDouble entries (resource fork + extended
attributes, quarantine included) and .DS_Store; Windows adds
Thumbs.db/desktop.ini. Bytes before the first local header are a
self-extracting stub or a hiding place; bytes after the end-of-
central-directory record survive every unzip. Symlink and setuid
entries, absolute/../ names (zip-slip, and a leak of the original
path), duplicate names and sensitive-looking names (.ssh, .env,
keys) are censused by category -- entry names, comment text,
uid/gid values and timestamps are never echoed.

archive_facts() is presence-only and extracts nothing.
strip_archive_metadata() rebuilds the archive: junk entries
dropped, comments/extras removed, timestamps normalised to the
ZIP epoch, permissions normalised, kept payloads SHA-256 proven
decompressed-identical, archive_facts re-run on the output.
Encrypted, symlink, duplicate-name and bomb-shaped archives are
refused honestly; entry NAMES are kept (renaming breaks the
archive), so a sensitive name stays a named warning.
"""
import hashlib
import os
import struct
import zipfile
from datetime import datetime, timezone

_EOCD = b"PK\x05\x06"
_CDFH = b"PK\x01\x02"
_LFH = b"PK\x03\x04"
_JUNK_BASENAMES = {".ds_store", "thumbs.db", "desktop.ini"}
_SENSITIVE = (".ssh/", "id_rsa", "id_ed25519", ".env", ".aws/",
              ".gnupg/", "credentials", ".pem", ".key", ".p12",
              "wallet", "seed phrase", "password")
_EXTRA_KINDS = {
    0x7875: ("unix_uid_gid", 3), 0x7855: ("unix_uid_gid", 3),
    0x5855: ("unix_uid_gid", 3), 0x756E: ("unix_uid_gid", 3),
    0x000A: ("ntfs_file_times", 2), 0x5455: ("extended_timestamp", 1),
    0x9901: ("winzip_aes", 1), 0x0017: ("strong_encryption", 2),
    0x4453: ("windows_acl", 3), 0x5356: ("windows_acl", 3),
    0x4F4C: ("original_location", 3), 0x6375: ("utf8_comment", 2),
    0x7075: ("unicode_path", 1), 0x0001: ("zip64", 0),
    0xA220: ("packaging_growth_hint", 1),
}
_METHODS = {0: "stored", 8: "deflate", 9: "deflate64", 12: "bzip2",
            14: "lzma", 93: "zstd", 95: "xz", 99: "aes"}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


def _find_eocd(data):
    """Last EOCD whose comment length lands exactly at a boundary;
    appended bytes after it are trailing, not part of the record."""
    best = None
    start = max(0, len(data) - 22 - 65535)
    pos = data.rfind(_EOCD, start)
    while pos != -1:
        if pos + 22 <= len(data):
            comment_len = struct.unpack_from("<H", data, pos + 20)[0]
            end = pos + 22 + comment_len
            if end <= len(data) and (best is None or end == len(data)):
                best = (pos, end, comment_len)
                if end == len(data):
                    break
        pos = data.rfind(_EOCD, start, pos)
    return best


def _parse_central(data, cd_off, cd_size, count):
    entries, pos = [], cd_off
    for _ in range(count):
        if data[pos:pos + 4] != _CDFH or pos + 46 > len(data):
            return entries, True
        (ver_made, _ver_need, flags, method, mtime, mdate, _crc,
         csize, usize, nlen, elen, clen, disk, _iattr, xattr,
         lho) = struct.unpack_from("<HHHHHHIIIHHHHHII", data, pos + 4)
        name = data[pos + 46:pos + 46 + nlen]
        extra = data[pos + 46 + nlen:pos + 46 + nlen + elen]
        entries.append({
            "name": name.decode("utf-8", "replace"),
            "flags": flags, "method": method, "mtime": mtime,
            "mdate": mdate, "csize": csize, "usize": usize,
            "extra": extra, "comment_len": clen, "disk": disk,
            "xattr": xattr, "lho": lho, "os": ver_made >> 8})
        pos += 46 + nlen + elen + clen
    return entries, pos != cd_off + cd_size


def _extra_walk(extra):
    kinds, ut_mtime, p = [], None, 0
    while p + 4 <= len(extra):
        tag, ln = struct.unpack_from("<HH", extra, p)
        body = extra[p + 4:p + 4 + ln]
        if tag == 0x5455 and len(body) >= 5 and body[0] & 1:
            ut_mtime = struct.unpack_from("<I", body, 1)[0]
        kinds.append((tag, ln))
        p += 4 + ln
    return kinds, ut_mtime


def _dos_epoch(mdate, mtime):
    try:
        return datetime(1980 + (mdate >> 9), (mdate >> 5) & 15,
                        mdate & 31, mtime >> 11, (mtime >> 5) & 63,
                        (mtime & 31) * 2,
                        tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def archive_facts(path):
    """ZIP-family container facts, zero models, nothing extracted.

    Presence-only leak census (uid/gid extras, comments, junk
    entries, symlink/setuid, sensitive/traversal names, prepended
    stub, appended bytes, DOS-vs-UT timezone inference), one
    share_gate. Entry names/values never echoed."""
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    found = _find_eocd(data)
    if found is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no ZIP end-of-central-directory record; "
                            "nothing extracted or decoded"}
    eocd_pos, eocd_end, archive_comment = found
    (disk, cd_disk, _n_disk, count, cd_size, cd_off) = \
        struct.unpack_from("<HHHHII", data, eocd_pos + 4)
    leaks, census = {}, {}
    # Self-extracting stub / prepended hiding place: readers accept
    # a shifted archive, so bytes before the first local header
    # (or before the central directory) ride along unseen.
    first = data.find(_LFH)
    prepended = first if first != -1 else cd_off
    if prepended > 0:
        _leak(leaks, "prepended_bytes_sfx_stub", 3)
    trailing = len(data) - eocd_end
    if trailing > 0:
        _leak(leaks, "appended_bytes_after_eocd",
              3 if trailing >= 64 else 2)
    if archive_comment:
        _leak(leaks, "archive_comment",
              3 if archive_comment >= 256 else 2)
    if disk or cd_disk:
        _leak(leaks, "multi_disk_archive", 2)
    # Central directory offset is written for the unshifted file;
    # a prepended stub shifts it by the same amount.
    entries, cd_bad = _parse_central(
        data, cd_off + prepended if cd_off + prepended <= eocd_pos
        else cd_off, cd_size, count)
    if cd_bad or len(entries) != count:
        _leak(leaks, "central_directory_inconsistent", 3)
    names = [e["name"] for e in entries]
    lower = [n.lower() for n in names]
    census["entries"] = len(entries)
    census["uncompressed_bytes_claimed"] = sum(
        e["usize"] for e in entries)
    census["compressed_bytes_claimed"] = sum(
        e["csize"] for e in entries)
    census["creator_os"] = sorted({e["os"] for e in entries})
    census["methods"] = sorted({_METHODS.get(e["method"],
                                              f"method_{e['method']}")
                                 for e in entries})
    census["extensions"] = sorted({
        os.path.splitext(n)[1].lower().lstrip(".")
        for n in names if not n.endswith("/") and "." in
        os.path.basename(n)})
    if len(set(names)) != len(names):
        _leak(leaks, "duplicate_entry_names", 3)
    if len(set(lower)) != len(lower) and \
            len(set(names)) == len(names):
        _leak(leaks, "case_colliding_entry_names", 2)
    tz_inferable = False
    for e in entries:
        name, low = e["name"], e["name"].lower()
        base = os.path.basename(low.rstrip("/"))
        if low.startswith("__macosx/") or base.startswith("._"):
            _leak(leaks, "appledouble_macosx_entry", 3)
        elif base in _JUNK_BASENAMES:
            _leak(leaks, "os_junk_entry", 2)
        if name.startswith(("/", "\\")) or \
                (len(name) > 2 and name[1] == ":"):
            _leak(leaks, "absolute_path_entry", 3)
        if ".." in name.replace("\\", "/").split("/"):
            _leak(leaks, "traversal_path_entry", 3)
        if any(s in low for s in _SENSITIVE):
            _leak(leaks, "sensitive_named_entry", 4)
        if e["comment_len"]:
            _leak(leaks, "entry_comment",
                  3 if e["comment_len"] >= 256 else 2)
        if e["flags"] & 1:
            aes = any(t == 0x9901 for t, _ in
                      _extra_walk(e["extra"])[0])
            _leak(leaks, "encrypted_entries_names_still_visible",
                  2 if aes else 3)  # ZipCrypto is weak/crackable
        mode = e["xattr"] >> 16
        if e["os"] == 3 and mode:
            if (mode & 0o170000) == 0o120000:
                _leak(leaks, "symlink_entry", 3)
            if mode & 0o6000:
                _leak(leaks, "setuid_setgid_entry", 3)
            if mode & 0o002:
                _leak(leaks, "world_writable_entry", 2)
        kinds, ut = _extra_walk(e["extra"])
        for tag, ln in kinds:
            kind, rank = _EXTRA_KINDS.get(
                tag, ("unknown_extra_field",
                      3 if ln >= 256 else 2))
            if rank:
                _leak(leaks, kind, rank)
        if ut is not None:
            dos = _dos_epoch(e["mdate"], e["mtime"])
            if dos is not None and abs(dos - ut) >= 900:
                tz_inferable = True
    if tz_inferable:
        _leak(leaks, "timezone_inferable_dos_vs_utc", 2)
    census["prepended_bytes"] = prepended
    census["archive_comment_bytes"] = archive_comment
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "zip", "size_bytes": size,
        "extension_mismatch": bool(ext) and ext not in (
            "zip", "jar", "apk", "epub", "docx", "xlsx", "pptx",
            "odt", "ods", "odp"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": trailing,
        "trailing_kind": "appended_after_eocd" if trailing else None,
        "share_gate": _gate(rank),
        "boundary": "central-directory census only; entry contents "
                    "are not extracted, scanned or claimed clean -- "
                    "a clean archive of dirty files still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _is_junk(name):
    low = name.lower()
    base = os.path.basename(low.rstrip("/"))
    return (low.startswith("__macosx/") or base.startswith("._")
            or base in _JUNK_BASENAMES)


def strip_archive_metadata(path, output_path):
    """Rebuild a ZIP without archive-level leaks.

    Drops __MACOSX/AppleDouble + OS junk entries, removes archive
    and entry comments and all extra fields (uid/gid, NTFS/UT
    times), normalises timestamps to the ZIP epoch and
    permissions to 0644/0755, drops prepended/appended bytes.
    Kept payloads are SHA-256 proven decompressed-identical and
    archive_facts re-runs on the output. Encrypted, symlink,
    duplicate-name and bomb-shaped archives are refused; entry
    names are kept, so sensitive names stay a named warning."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = archive_facts(path)
    if before["format"] != "zip":
        raise ValueError("not a ZIP archive by central directory; "
                         "nothing written")
    leaks = set(before["metadata_leaks"])
    for bad, why in (("encrypted_entries_names_still_visible",
                      "encrypted entries cannot be rebuilt without "
                      "the password"),
                     ("symlink_entry",
                      "symlink entries are not rebuilt (target "
                      "semantics would change)"),
                     ("duplicate_entry_names",
                      "duplicate names are ambiguous to rebuild")):
        if bad in leaks:
            raise ValueError(f"{why}; nothing written")
    claimed = before["metadata_census"]["uncompressed_bytes_claimed"]
    if claimed > 2_000_000_000 or (
            before["size_bytes"] and
            claimed / max(before["size_bytes"], 1) > 1000):
        raise ValueError("bomb-shaped archive (claimed size/ratio); "
                         "nothing written")
    dropped, kept_hashes, warnings = [], {}, []
    with zipfile.ZipFile(path) as zin, \
            zipfile.ZipFile(output_path, "w",
                            zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if _is_junk(info.filename):
                dropped.append("os_junk_or_appledouble")
                continue
            payload = b"" if info.is_dir() else zin.read(info)
            kept_hashes[info.filename] = hashlib.sha256(
                payload).hexdigest()
            new = zipfile.ZipInfo(info.filename,
                                  date_time=(1980, 1, 1, 0, 0, 0))
            new.compress_type = (zipfile.ZIP_STORED if info.is_dir()
                                 else zipfile.ZIP_DEFLATED)
            new.external_attr = (0o40755 if info.is_dir()
                                 else 0o100644) << 16
            new.create_system = 3
            zout.writestr(new, payload)
    identical = True
    with zipfile.ZipFile(output_path) as zcheck:
        if zcheck.comment:
            identical = False
        for info in zcheck.infolist():
            payload = b"" if info.is_dir() else zcheck.read(info)
            if hashlib.sha256(payload).hexdigest() != \
                    kept_hashes.get(info.filename):
                identical = False
    if "sensitive_named_entry" in leaks:
        warnings.append("sensitive-named entries kept by name "
                        "(renaming would break the archive) -- "
                        "inspect before sharing")
    if "absolute_path_entry" in leaks or \
            "traversal_path_entry" in leaks:
        warnings.append("absolute/traversal entry names kept -- "
                        "inspect before sharing")
    warnings.append("entry contents are byte-identical, not "
                    "cleaned: strip each file before archiving")
    after = archive_facts(output_path)
    verdict = ("clean" if after["share_gate"] == "clean_to_share"
               and identical and not warnings[:-1]
               else "inspect_output")
    return {"verdict": verdict, "payload_identical": identical,
            "entries_kept": len(kept_hashes),
            "entries_dropped": len(dropped),
            "share_gate_before": before["share_gate"],
            "share_gate_after": after["share_gate"],
            "leaks_before": before["metadata_leaks"],
            "leaks_after": after["metadata_leaks"],
            "warnings": warnings}
