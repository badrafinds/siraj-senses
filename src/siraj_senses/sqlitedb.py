"""SQLite container mirror: DELETE is not erasure.

A shared .db looks like live rows only. It is not. Unless the
writer used secure_delete=ON (nothing in the file records that),
deleted cells survive as freeblocks inside live pages, defragmented
cells linger in the unallocated gap, and dropped/emptied pages sit
on the freelist with their old bytes intact -- all recoverable by
anyone who reads pages instead of querying. The 100-byte header
fingerprints the creator too: application_id + user_version name
the app and its schema generation, the change counter counts every
write transaction ever, the schema cookie counts schema edits, and
the SQLite version number names the writer build. WAL mode splits
the database across -wal/-shm sidecars: share the .db alone and the
recipient may get stale state, share the sidecars and uncheckpointed
rows ride along. Bytes appended after the last page survive every
open. Reserved bytes per page mean an extension (checksums or
page-level encryption) touched the file.

sqlite_facts() parses the header and walks pages manually -- the
database is never opened, no query runs, no WAL is checkpointed,
and cell content is never echoed: only counts of nonzero bytes in
places live data cannot be. strip_sqlite_metadata() rebuilds with
VACUUM INTO (live rows only: freelist, freeblocks and unallocated
remnants dropped), zeroes application_id/user_version, and proves
schema shape + per-table row counts identical before/after.
Sidecar-present and reserved-byte databases are refused honestly.
Live data and schema/table names are kept -- this cleans deleted
space and fingerprints, not the database you meant to share.
"""
import os
import sqlite3
import struct

from .archive import _gate, _leak

_MAGIC = b"SQLite format 3\0"
_PAGE_TYPES = {2: "index_interior", 5: "table_interior",
               10: "index_leaf", 13: "table_leaf"}
_ENCODINGS = {1: "utf-8", 2: "utf-16le", 3: "utf-16be"}


def _u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def _nonzero(b):
    return sum(1 for x in b if x)


def sqlite_facts(path):
    """Manual header + page walk; never opens the database."""
    size = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 100 or data[:16] != _MAGIC:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [],
                "boundary": "no SQLite format 3 header; database "
                            "not opened, nothing queried"}
    page_size = _u16(data, 16)
    if page_size == 1:
        page_size = 65536
    leaks, census = {}, {}
    if page_size < 512 or page_size & (page_size - 1):
        return {"format": "sqlite", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": ["invalid_page_size"],
                "boundary": "page size is not a power of two in "
                            "512..65536; page walk refused"}
    write_v, read_v = data[18], data[19]
    reserved = data[20]
    change_counter = _u32(data, 24)
    page_count = _u32(data, 28)
    freelist_trunk, freelist_count = _u32(data, 32), _u32(data, 36)
    schema_cookie = _u32(data, 40)
    auto_vacuum = _u32(data, 52)
    encoding = _ENCODINGS.get(_u32(data, 56), "unknown")
    user_version, application_id = _u32(data, 60), _u32(data, 68)
    incremental_vacuum = _u32(data, 64)
    version_number = _u32(data, 96)
    whole_pages = len(data) // page_size
    trailing = len(data) - whole_pages * page_size
    census.update({
        "page_size": page_size, "pages_in_file": whole_pages,
        "pages_declared": page_count,
        "wal_mode": write_v == 2 or read_v == 2,
        "reserved_bytes_per_page": reserved,
        "change_counter": change_counter,
        "schema_cookie": schema_cookie,
        "freelist_pages_declared": freelist_count,
        "auto_vacuum": bool(auto_vacuum),
        "incremental_vacuum": bool(incremental_vacuum),
        "text_encoding": encoding,
        "sqlite_version_number": version_number,
        "application_id_present": bool(application_id),
        "user_version_present": bool(user_version),
        "trailing_bytes": trailing})
    if application_id or user_version:
        _leak(leaks, "application_fingerprint", 1)
    if change_counter > 1:
        _leak(leaks, "write_history_change_counter", 1)
    if reserved:
        _leak(leaks, "reserved_bytes_extension_or_encryption", 2)
    if trailing:
        _leak(leaks, "appended_bytes_after_last_page", 3
              if _nonzero(data[len(data) - trailing:]) else 1)
    if page_count and page_count != whole_pages:
        _leak(leaks, "declared_page_count_mismatch", 2)
    # Sidecars: the one-file database is three files in WAL mode.
    sidecars = {}
    for suffix in ("-wal", "-shm", "-journal"):
        p = str(path) + suffix
        if os.path.exists(p):
            sidecars[suffix] = os.path.getsize(p)
    census["sidecars"] = sidecars
    if sidecars.get("-wal"):
        _leak(leaks, "wal_sidecar_uncheckpointed_rows", 3)
    if sidecars.get("-journal"):
        _leak(leaks, "rollback_journal_sidecar", 3)
    if census["wal_mode"] and not sidecars.get("-wal"):
        _leak(leaks, "wal_mode_shared_without_wal_may_be_stale", 2)
    # Freelist walk: trunk pages chain + name leaf pages. Old cell
    # bytes stay unless secure_delete chased them (unrecorded).
    freelist_pages, trunk, seen = set(), freelist_trunk, set()
    freelist_remnant = 0
    while trunk and trunk not in seen and trunk <= whole_pages:
        seen.add(trunk)
        freelist_pages.add(trunk)
        page = data[(trunk - 1) * page_size:trunk * page_size]
        if len(page) < 8:
            break
        nxt, n_leaf = _u32(page, 0), _u32(page, 4)
        header_bytes = 8 + 4 * min(n_leaf,
                                   (page_size - 8) // 4)
        freelist_remnant += _nonzero(page[header_bytes:])
        for i in range(min(n_leaf, (page_size - 8) // 4)):
            leaf = _u32(page, 8 + 4 * i)
            if 1 <= leaf <= whole_pages:
                freelist_pages.add(leaf)
                freelist_remnant += _nonzero(
                    data[(leaf - 1) * page_size:leaf * page_size])
        trunk = nxt
    census["freelist_pages_found"] = len(freelist_pages)
    census["freelist_remnant_nonzero_bytes"] = freelist_remnant
    if freelist_pages and freelist_remnant:
        _leak(leaks, "freelist_deleted_content_remnant", 4)
    elif freelist_pages:
        _leak(leaks, "freelist_pages_present", 1)
    # B-tree page walk: freeblocks + unallocated gaps + fragments.
    types, freeblocks, freeblock_remnant = {}, 0, 0
    unallocated_remnant, fragmented, overflow_or_other = 0, 0, 0
    for pno in range(1, whole_pages + 1):
        if pno in freelist_pages:
            continue
        page = data[(pno - 1) * page_size:pno * page_size]
        hdr = 100 if pno == 1 else 0
        if len(page) < hdr + 8 or page[hdr] not in _PAGE_TYPES:
            overflow_or_other += 1
            continue
        ptype = page[hdr]
        types[_PAGE_TYPES[ptype]] = types.get(_PAGE_TYPES[ptype], 0) + 1
        hdr_len = 12 if ptype in (2, 5) else 8
        first_freeblock = _u16(page, hdr + 1)
        n_cells = _u16(page, hdr + 3)
        content_start = _u16(page, hdr + 5) or 65536
        fragmented += page[hdr + 7]
        gap_start = hdr + hdr_len + 2 * n_cells
        if gap_start < content_start <= page_size:
            unallocated_remnant += _nonzero(
                page[gap_start:content_start])
        off, guard = first_freeblock, 0
        while off and guard <= page_size // 4:
            guard += 1
            if off + 4 > page_size:
                break
            nxt, fb_size = _u16(page, off), _u16(page, off + 2)
            freeblocks += 1
            if fb_size >= 4 and off + fb_size <= page_size:
                freeblock_remnant += _nonzero(
                    page[off + 4:off + fb_size])
            if nxt <= off:  # chain must advance; corrupt = stop
                break
            off = nxt
    census.update({
        "btree_pages": types, "overflow_or_other_pages":
        overflow_or_other, "freeblocks": freeblocks,
        "freeblock_remnant_nonzero_bytes": freeblock_remnant,
        "unallocated_remnant_nonzero_bytes": unallocated_remnant,
        "fragmented_free_bytes": fragmented})
    if freeblock_remnant:
        _leak(leaks, "freeblock_deleted_content_remnant", 3)
    if unallocated_remnant:
        _leak(leaks, "unallocated_deleted_content_remnant", 3)
    if fragmented:
        _leak(leaks, "fragmented_free_bytes", 1)
    rank = max(leaks.values(), default=0)
    return {"format": "sqlite", "size_bytes": size, "census": census,
            "metadata_leaks": sorted(leaks), "leak_ranks": leaks,
            "max_rank": rank, "share_gate": _gate(rank),
            "boundary": "header + page walk only; database never "
                        "opened, no query run, cell content never "
                        "echoed -- nonzero-byte counts in deleted "
                        "space only; secure_delete setting is not "
                        "recorded in the file, so remnants are "
                        "measured, not assumed"}


def _shape(db_path):
    """Schema shape + per-table row counts (names stay internal)."""
    uri = "file:" + os.path.abspath(db_path) + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        objects = con.execute(
            "SELECT type, name, sql FROM sqlite_schema "
            "ORDER BY type, name").fetchall()
        counts = {}
        for typ, name, _sql in objects:
            if typ == "table":
                q = '"' + name.replace('"', '""') + '"'
                counts[name] = con.execute(
                    f"SELECT count(*) FROM {q}").fetchone()[0]
        return objects, counts
    finally:
        con.close()


def strip_sqlite_metadata(path, output_path):
    """VACUUM INTO rebuild: live rows only, fingerprints zeroed."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("output must differ from input")
    facts = sqlite_facts(path)
    if facts["format"] != "sqlite":
        raise ValueError("not a SQLite format 3 database")
    if facts["census"]["reserved_bytes_per_page"]:
        raise ValueError("reserved bytes per page: extension or "
                         "page encryption present, rebuild refused")
    for suffix in ("-wal", "-journal"):
        p = str(path) + suffix
        if os.path.exists(p) and os.path.getsize(p):
            raise ValueError(f"{suffix} sidecar present: checkpoint/"
                             "close the database first so no "
                             "uncheckpointed rows are dropped")
    if os.path.exists(output_path):
        os.remove(output_path)
    before_objects, before_counts = _shape(path)
    uri = "file:" + os.path.abspath(path) + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        con.execute("VACUUM INTO ?",
                    (os.path.abspath(output_path),))
    finally:
        con.close()
    con = sqlite3.connect(output_path)
    try:
        con.execute("PRAGMA application_id=0")
        con.execute("PRAGMA user_version=0")
        con.execute("PRAGMA secure_delete=ON")
        con.commit()
    finally:
        con.close()
    after_objects, after_counts = _shape(output_path)
    identical = (before_objects == after_objects
                 and before_counts == after_counts)
    out_facts = sqlite_facts(output_path)
    return {"verdict": "stripped" if identical else "shape_changed",
            "schema_and_row_counts_identical": identical,
            "tables": len(before_counts),
            "rows_total": sum(before_counts.values()),
            "input": facts, "output": out_facts,
            "boundary": "live data + schema/table names kept; "
                        "deleted-space remnants and application "
                        "fingerprint removed; change counter "
                        "restarts from the rebuild"}
