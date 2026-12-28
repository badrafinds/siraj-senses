"""ISO 9660 container mirror: one disc, three inventories.

An .iso is not one filesystem but up to three parallel ones
sharing the same file data. The plain ISO 9660 tree mangles
names to 8.3 uppercase with a ;version suffix. A Joliet
Supplementary Volume Descriptor carries a second, independent
tree with real long names in UCS-2. Rock Ridge system-use
entries in the plain tree carry a third inventory: POSIX long
names (NM), uid/gid and mode (PX), symlink targets (SL),
creation/access/attribute/backup timestamps (TF). A file that
looks like README.TXT;1 in the plain tree can be named for a
person, a key, or a home path in the other two -- and every
listing tool shows a different one. The volume descriptors
themselves name people: publisher and data-preparer
identifiers (128 bytes each, or a "_" pointer to an extended
information file in the root), application identifier (the
authoring tool and often its version), volume-set identifier,
copyright/abstract/bibliographic file identifiers, four volume
dates with GMT offsets, and a 512-byte application-used area
authoring tools scribble in. An El Torito boot record adds a
boot catalog whose validation entry carries a manufacturer /
developer ID string and boot images nobody listed. Sectors
0-15 (the system area) can hide an isohybrid MBR/GPT. A UDF
bridge (NSR02/NSR03 descriptors) is a fourth tree this census
names not-censused, never clean. Bytes past the declared
volume size ride along unseen.

iso_facts() walks the descriptors and all three trees
manually, presence-only: names classified by category, never
echoed; publisher/preparer/application text, dates, ids and
symlink targets never echoed; nothing extracted. The original
combination is the divergence census: sensitive names visible
only in the Joliet or Rock Ridge tree rank above ones the
plain tree already shows, because the sharer checked the
wrong inventory. strip_iso_metadata() copies the image and
blanks the descriptor identifiers, volume dates,
application-used/reserved areas, directory recording dates,
Rock Ridge TF timestamps and PX uid/gid, and the boot-catalog
ID string in place (size-preserving, so every extent stays
valid), file-data extents SHA-256 proven identical, facts
re-run on the output. Names in all three trees, symlink
targets, the boot image, the volume label and the system area
are kept (removing them breaks the disc), so they stay named
warnings.
"""
import hashlib
import os
import struct

SECTOR = 2048
_SENSITIVE = (".ssh", "id_rsa", "id_ed25519", ".env", ".aws",
              ".gnupg", "credentials", ".pem", ".key", ".p12",
              "wallet", "seed", "password", "passwd")
_JUNK = {".ds_store", "thumbs.db", "desktop.ini"}
_MAX_DESCRIPTORS = 64
_MAX_ENTRIES = 200000
_MAX_DEPTH = 32
_ID_FIELDS = (  # offset, length, census key, leak kind, rank
    (190, 128, "volume_set_id", "volume_set_identifier", 2),
    (318, 128, "publisher_id", "publisher_identifier", 3),
    (446, 128, "preparer_id", "data_preparer_identifier", 3),
    (574, 128, "application_id", "application_identifier", 2),
    (702, 37, "copyright_file_id", "copyright_file_identifier", 2),
    (739, 37, "abstract_file_id", "abstract_file_identifier", 2),
    (776, 37, "bibliographic_file_id",
     "bibliographic_file_identifier", 2),
)
_DATE_FIELDS = ((813, "creation"), (830, "modification"),
                (847, "expiration"), (864, "effective"))


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


def _both32(b):
    return struct.unpack("<I", b[:4])[0]


def _both16(b):
    return struct.unpack("<H", b[:2])[0]


class _Image:
    """Random-access reads; an .iso can be gigabytes."""

    def __init__(self, path):
        self.size = os.path.getsize(path)
        self.f = open(path, "rb")

    def read(self, offset, length):
        if offset < 0 or length < 0 or offset >= self.size:
            return b""
        self.f.seek(offset)
        return self.f.read(min(length, self.size - offset))

    def sector(self, number):
        return self.read(number * SECTOR, SECTOR)

    def close(self):
        self.f.close()


def _blank(field):
    return not field.strip(b" \x00")


def _date_set(field):
    return bool(field[:16].strip(b"0 \x00"))


def _classify(name, tree, leaks, census, sensitive_trees):
    norm = name.lower().replace("\\", "/")
    base = norm.rstrip("/").rsplit("/", 1)[-1]
    if base in _JUNK or base.startswith("._"):
        _leak(leaks, "os_junk_entry", 2)
    if any(s in norm for s in _SENSITIVE):
        sensitive_trees.add(tree)
    if name.startswith(("/", "\\")) or ".." in norm.split("/"):
        _leak(leaks, "absolute_or_traversal_name", 3)


def _rr_entries(img, su, su_offset, leaks, census, patches,
                rr_names, depth=0):
    """Walk Rock Ridge system-use entries; follow CE areas."""
    pos = 0
    while pos + 4 <= len(su):
        sig = su[pos:pos + 2]
        length = su[pos + 2]
        if length < 4 or pos + length > len(su):
            break
        body = su[pos:pos + length]
        at = su_offset + pos
        census.setdefault("rock_ridge_entries", set()).add(
            sig.decode("ascii", "replace"))
        if sig == b"PX" and length >= 36:
            uid, gid = _both32(body[20:28]), _both32(body[28:36])
            if uid or gid:
                _leak(leaks, "rock_ridge_uid_gid", 2)
                patches.append((at + 20, 16, b"\x00" * 16))
        elif sig == b"NM" and length > 5:
            rr_names.append(body[5:].decode("utf-8", "replace"))
            _leak(leaks, "rock_ridge_real_names", 2)
        elif sig == b"SL" and length > 5:
            _leak(leaks, "rock_ridge_symlink_target", 2)
        elif sig == b"TF" and length > 5:
            flags = body[4]
            kinds = ("creation", "modification", "access",
                     "attributes", "backup", "expiration",
                     "effective")
            present = [k for i, k in enumerate(kinds)
                       if flags & (1 << i)]
            step = 17 if flags & 0x80 else 7
            if present and any(body[5:5 + step * len(present)]):
                census.setdefault("rock_ridge_timestamps",
                                  set()).update(present)
                _leak(leaks, "rock_ridge_timestamps", 2)
                patches.append((at + 5, step * len(present),
                                b"\x00" * step * len(present)))
        elif sig in (b"CL", b"PL", b"RE"):
            _leak(leaks, "rock_ridge_relocated_directory", 1)
        elif sig == b"CE" and length >= 28 and depth < 4:
            extent, offset = _both32(body[4:12]), _both32(body[12:20])
            cont_len = _both32(body[20:28])
            cont_at = extent * SECTOR + offset
            cont = img.read(cont_at, min(cont_len, 65536))
            _rr_entries(img, cont, cont_at, leaks, census,
                        patches, rr_names, depth + 1)
        pos += length


def _walk_tree(img, root_record, tree, leaks, census, patches,
               names, rr_names, payload_extents):
    """Walk one directory tree; record names, dates, payload."""
    seen = set()
    stack = [(_both32(root_record[2:10]),
              _both32(root_record[10:18]), 0)]
    count = 0
    while stack:
        extent, size, depth = stack.pop()
        if extent in seen or depth > _MAX_DEPTH:
            continue
        seen.add(extent)
        data = img.read(extent * SECTOR, min(size, 64 * 1024 * 1024))
        pos = 0
        while pos < len(data):
            rec_len = data[pos]
            if rec_len == 0:  # padding to next sector boundary
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            if rec_len < 34 or pos + rec_len > len(data):
                break
            rec = data[pos:pos + rec_len]
            rec_at = extent * SECTOR + pos
            pos += rec_len
            count += 1
            if count > _MAX_ENTRIES:
                _leak(leaks, "entry_count_over_census_cap", 2)
                return
            name_len = rec[32]
            raw_name = rec[33:33 + name_len]
            if raw_name in (b"\x00", b"\x01"):
                # self/parent: still census system use (SP/ER)
                su_at = 33 + name_len + (0 if name_len % 2 else 1)
                if tree == "iso" and su_at < rec_len:
                    _rr_entries(img, rec[su_at:], rec_at + su_at,
                                leaks, census, patches, rr_names)
                continue
            flags = rec[25]
            if tree == "joliet":
                name = raw_name.decode("utf-16-be", "replace")
            else:
                name = raw_name.decode("ascii", "replace")
                if ";" in name:
                    census["version_suffix_entries"] = \
                        census.get("version_suffix_entries", 0) + 1
                    name = name.rsplit(";", 1)[0]
            names.append(name)
            if rec[1]:  # extended attribute record length
                _leak(leaks, "extended_attribute_records", 2)
            if flags & 0x01:
                _leak(leaks, "hidden_entries", 2)
            if flags & 0x04:
                _leak(leaks, "associated_resource_fork_entries", 2)
            if flags & 0x80:
                _leak(leaks, "multi_extent_entries", 1)
            if any(rec[18:25]):
                census.setdefault("recording_dates", set()).add(tree)
                _leak(leaks, "recording_dates", 1)
                patches.append((rec_at + 18, 7, b"\x00" * 7))
                if rec[24] not in (0, 100):  # GMT offset byte
                    _leak(leaks, "recording_date_timezone", 2)
            su_at = 33 + name_len + (0 if name_len % 2 else 1)
            if tree == "iso" and su_at < rec_len:
                _rr_entries(img, rec[su_at:], rec_at + su_at,
                            leaks, census, patches, rr_names)
            entry_extent = _both32(rec[2:10])
            entry_size = _both32(rec[10:18])
            if flags & 0x02:
                census.setdefault("directories", {})[tree] = \
                    census.get("directories", {}).get(tree, 0) + 1
                stack.append((entry_extent, entry_size, depth + 1))
            else:
                census.setdefault("files", {})[tree] = \
                    census.get("files", {}).get(tree, 0) + 1
                if tree == "iso":
                    payload_extents.append((entry_extent, entry_size))


def _descriptor(number, sector, leaks, census, patches):
    """Census one PVD/SVD; return its root record or None."""
    base = number * SECTOR
    if not _blank(sector[8:40]):
        census["system_identifier"] = True
        _leak(leaks, "system_identifier", 1)
        patches.append((base + 8, 32, b" " * 32))
    if not _blank(sector[40:72]):
        census["volume_label"] = True
    for offset, length, key, kind, rank in _ID_FIELDS:
        field = sector[offset:offset + length]
        if _blank(field):
            continue
        census.setdefault(key, True)
        _leak(leaks, kind, rank)
        if field[:1] == b"_":
            _leak(leaks, "extended_information_file_reference", 3)
        patches.append((base + offset, length, b" " * length))
    for offset, key in _DATE_FIELDS:
        field = sector[offset:offset + 17]
        if _date_set(field):
            census.setdefault("volume_dates", set()).add(key)
            _leak(leaks, "volume_dates", 1)
            if len(field) == 17 and field[16] not in (0, 100):
                _leak(leaks, "volume_date_timezone", 2)
            patches.append((base + offset, 17,
                            b"0" * 16 + b"\x00"))
    if sector[883:1395].strip(b"\x00 "):
        census["application_used_area"] = True
        _leak(leaks, "application_used_area", 2)
        patches.append((base + 883, 512, b"\x00" * 512))
    if sector[1395:2048].strip(b"\x00 "):
        census["descriptor_reserved_area"] = True
        _leak(leaks, "descriptor_reserved_area", 2)
        patches.append((base + 1395, SECTOR - 1395,
                        b"\x00" * (SECTOR - 1395)))
    return sector[156:190]


def _boot_catalog(img, lba, leaks, census, patches):
    data = img.read(lba * SECTOR, SECTOR)
    if len(data) < 64 or data[0] != 1 or data[30:32] != b"\x55\xaa":
        _leak(leaks, "boot_catalog_unreadable", 2)
        return
    census["boot_platform"] = data[1]
    if not _blank(data[4:28]):
        census["boot_manufacturer_id"] = True
        _leak(leaks, "boot_manufacturer_identifier", 2)
        patches.append((lba * SECTOR + 4, 24, b"\x00" * 24))
    entries = 0
    pos = 32
    while pos + 32 <= len(data):
        entry = data[pos:pos + 32]
        if entry[0] == 0x88:
            entries += 1
            census["boot_media_types"] = sorted(set(
                census.get("boot_media_types", [])) | {entry[1]})
        elif entry[0] in (0x90, 0x91):  # section header
            census["boot_section_headers"] = \
                census.get("boot_section_headers", 0) + 1
            if entry[0] == 0x91:
                pos += 32
                break
        elif not entry.strip(b"\x00"):
            break
        pos += 32
    census["boot_images"] = entries
    if entries:
        _leak(leaks, "bootable_image", 2)
    if entries > 1:
        _leak(leaks, "multiple_boot_images", 2)


def _parse(img, leaks, census, patches):
    """Return (pvd_root, joliet_root, payload_extents) or None."""
    if img.size < 17 * SECTOR:
        return None
    system_area = img.read(0, 16 * SECTOR)
    if system_area.strip(b"\x00"):
        census["system_area_nonzero"] = True
        _leak(leaks, "system_area_content", 2)
        if system_area[510:512] == b"\x55\xaa":
            census["isohybrid_mbr"] = True
            _leak(leaks, "isohybrid_mbr_partition_table", 2)
        if system_area[512:520] == b"EFI PART":
            census["isohybrid_gpt"] = True
            _leak(leaks, "isohybrid_gpt_partition_table", 2)
    pvd_root = joliet_root = None
    volume_blocks = None
    for number in range(16, 16 + _MAX_DESCRIPTORS):
        sector = img.sector(number)
        if len(sector) < SECTOR:
            break
        ident = sector[1:6]
        if ident in (b"BEA01", b"NSR02", b"NSR03", b"TEA01",
                     b"BOOT2"):
            census.setdefault("udf_descriptors", set()).add(
                ident.decode())
            _leak(leaks, "udf_tree_not_censused", 2)
            continue
        if ident != b"CD001":
            break
        dtype = sector[0]
        census.setdefault("descriptor_types", set()).add(dtype)
        if dtype == 255:
            break
        if dtype == 0:
            if sector[7:39].rstrip(b"\x00 ") == \
                    b"EL TORITO SPECIFICATION":
                census["el_torito"] = True
                catalog = struct.unpack("<I", sector[71:75])[0]
                _boot_catalog(img, catalog, leaks, census, patches)
            else:
                _leak(leaks, "unknown_boot_record", 2)
        elif dtype in (1, 2):
            root = _descriptor(number, sector, leaks, census, patches)
            if dtype == 1 and pvd_root is None:
                pvd_root = root
                volume_blocks = _both32(sector[80:88])
                census["logical_block_size"] = _both16(sector[128:132])
            if dtype == 2:
                escape = sector[88:120]
                if escape[:3] in (b"%\x2f@", b"%\x2fC", b"%\x2fE"):
                    census["joliet_level"] = \
                        {0x40: 1, 0x43: 2, 0x45: 3}[escape[2]]
                    if joliet_root is None:
                        joliet_root = root
                else:
                    _leak(leaks, "non_joliet_supplementary_tree", 2)
        elif dtype == 3:
            _leak(leaks, "volume_partition_descriptor", 2)
    if pvd_root is None:
        return None
    if volume_blocks:
        declared = volume_blocks * SECTOR
        census["declared_volume_bytes"] = declared
        if img.size > declared:
            census["appended_bytes"] = img.size - declared
            _leak(leaks, "appended_bytes_after_volume",
                  3 if img.size - declared >= 64 else 2)
        elif img.size < declared:
            _leak(leaks, "truncated_volume", 2)
    return pvd_root, joliet_root


def _census(path):
    img = _Image(path)
    try:
        leaks, census, patches = {}, {}, []
        parsed = _parse(img, leaks, census, patches)
        if parsed is None:
            return img.size, None, leaks, census, patches, []
        pvd_root, joliet_root = parsed
        names = {"iso": [], "joliet": [], "rock_ridge": []}
        payload = []
        _walk_tree(img, pvd_root, "iso", leaks, census, patches,
                   names["iso"], names["rock_ridge"], payload)
        if joliet_root is not None:
            _walk_tree(img, joliet_root, "joliet", leaks, census,
                       patches, names["joliet"], [], [])
        sensitive_trees = set()
        for tree, tree_names in names.items():
            for name in tree_names:
                _classify(name, tree, leaks, census, sensitive_trees)
        if sensitive_trees:
            census["sensitive_name_trees"] = sorted(sensitive_trees)
            if "iso" in sensitive_trees:
                _leak(leaks, "sensitive_named_entry", 4)
            else:
                # The sharer listed the plain tree and saw nothing:
                # the real name lives only in Joliet / Rock Ridge.
                _leak(leaks, "sensitive_name_hidden_in_other_tree", 4)
        if names["joliet"] and len(names["joliet"]) != len(names["iso"]):
            _leak(leaks, "tree_inventory_divergence", 2)
        if names["rock_ridge"]:
            census["rock_ridge_named_entries"] = \
                len(names["rock_ridge"])
        for key in ("descriptor_types", "udf_descriptors",
                    "volume_dates", "recording_dates",
                    "rock_ridge_entries", "rock_ridge_timestamps"):
            if key in census:
                census[key] = sorted(census[key])
        return img.size, names, leaks, census, patches, payload
    finally:
        img.close()


def iso_facts(path):
    """ISO 9660 container facts, zero models, nothing extracted.

    Presence-only census across all three inventories (plain
    ISO tree, Joliet tree, Rock Ridge names/uid/gid/symlinks/
    timestamps), publisher/preparer/application identifiers,
    volume dates + timezones, application-used area, El Torito
    boot catalog, isohybrid system area, UDF bridge named
    not-censused, appended bytes; one share_gate. Names,
    identifier text, dates and ids never echoed."""
    size, names, leaks, census, _patches, _payload = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if names is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no ISO 9660 primary volume descriptor "
                            "at sector 16; nothing extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "iso9660", "size_bytes": size,
        "extension_mismatch": bool(ext) and ext not in ("iso", "img"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("appended_bytes", 0),
        "trailing_kind": "appended_after_declared_volume"
        if census.get("appended_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "descriptor + directory census only; file "
                    "contents are not extracted, scanned or "
                    "claimed clean -- a clean image of dirty "
                    "files still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _payload_hash(path, extents):
    digest = hashlib.sha256()
    img = _Image(path)
    try:
        for extent, size in extents:
            remaining, at = size, extent * SECTOR
            while remaining > 0:
                chunk = img.read(at, min(remaining, 1024 * 1024))
                if not chunk:
                    break
                digest.update(chunk)
                at += len(chunk)
                remaining -= len(chunk)
    finally:
        img.close()
    return digest.digest()


def strip_iso_metadata(path, output_path):
    """Copy an ISO blanking descriptor/directory leaks in place.

    Blanks publisher/preparer/application/volume-set and
    copyright/abstract/bibliographic identifiers, volume dates,
    application-used/reserved areas, directory recording dates,
    Rock Ridge TF timestamps and PX uid/gid, and the boot
    catalog ID string; size-preserving so every extent stays
    valid, file-data extents SHA-256 proven identical, facts
    re-run on the output. Names in all three trees, symlink
    targets, boot image, volume label and system area are kept,
    so they stay named warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = iso_facts(path)
    if before["format"] != "iso9660":
        raise ValueError("not an ISO 9660 image by descriptor; "
                         "nothing written")
    _size, _names, _leaks, _census_d, patches, payload = \
        _census(path)
    digest_before = _payload_hash(path, payload)
    with open(path, "rb") as src, open(output_path, "wb") as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
    blanked = {"system_identifier", "volume_set_identifier",
               "publisher_identifier", "data_preparer_identifier",
               "application_identifier",
               "copyright_file_identifier",
               "abstract_file_identifier",
               "bibliographic_file_identifier", "volume_dates",
               "volume_date_timezone", "application_used_area",
               "descriptor_reserved_area", "recording_dates",
               "recording_date_timezone", "rock_ridge_uid_gid",
               "rock_ridge_timestamps",
               "boot_manufacturer_identifier"}
    dropped = []
    with open(output_path, "r+b") as f:
        for offset, length, blank in patches:
            f.seek(offset)
            if f.read(length) != blank:
                f.seek(offset)
                f.write(blank)
    if patches:
        dropped = sorted(set(before["metadata_leaks"]) & blanked)
    identical = digest_before == _payload_hash(output_path, payload) \
        and os.path.getsize(output_path) == os.path.getsize(path)
    before_leaks = set(before["metadata_leaks"])
    warnings = []
    if "sensitive_named_entry" in before_leaks or \
            "sensitive_name_hidden_in_other_tree" in before_leaks:
        warnings.append("sensitive-named entries kept by name in "
                        "one or more trees (renaming breaks the "
                        "disc) -- inspect before sharing")
    if "rock_ridge_real_names" in before_leaks:
        warnings.append("Rock Ridge real names kept -- the plain "
                        "tree is not the whole inventory")
    if "rock_ridge_symlink_target" in before_leaks:
        warnings.append("Rock Ridge symlink targets kept")
    if "bootable_image" in before_leaks:
        warnings.append("El Torito boot image kept and bootable")
    if "udf_tree_not_censused" in before_leaks:
        warnings.append("UDF tree present and not censused or "
                        "stripped -- inspect before sharing")
    if "system_area_content" in before_leaks:
        warnings.append("system area (sectors 0-15) kept as-is")
    if "appended_bytes_after_volume" in before_leaks:
        warnings.append("appended bytes after the declared volume "
                        "kept (size-preserving strip)")
    warnings.append("file contents are byte-identical, not "
                    "cleaned: strip each file before imaging")
    after = iso_facts(output_path)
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
