"""PE container mirror: the release build names its builder.

A Windows .exe/.dll built in Release, with no .pdb shipped,
still carries the absolute path the build wrote its symbols
to: the debug directory (data directory 6) points at
IMAGE_DEBUG_DIRECTORY records, and the CodeView record
(RSDS/NB10) holds a GUID, an age and a NUL-terminated PDB
path exactly as the build machine spelled it -- routinely
C:\\Users\\<name>\\source\\..., handing over the developer's
account username, internal project name and drive layout.
The GUID+age are the PDB's identity, so they correlate this
binary with any PDB that ever surfaces. Modern SDKs add
more witnesses: a PDB-checksum entry (type 19), an embedded
Portable PDB deflated into the binary itself (type 17), or
a reproducible-build marker (type 16).

Three more independent witnesses name the build machine.
The COFF header timestamp is the link wall-clock (unless
/Brepro replaced it with a hash, which decodes to an
implausible date); each debug entry carries its own
timestamp, and witnesses that disagree mean one was edited.
The undocumented Rich header between the DOS stub and the
PE signature (DanS...Rich, XOR-keyed) lists which compiler/
assembler/linker builds contributed how many objects. The
version resource (.rsrc) holds CompanyName, OriginalFilename
(the name it was built as, not the name it ships as),
InternalName, LegalCopyright and free-text Comments. A
certificate table (directory 4, a file offset, not an RVA)
names the signer; bytes past the last section and the
certificate are an overlay nobody listed; a legacy COFF
symbol table keeps internal names. Home-path strings also
survive outside the PDB record, baked into assert/__FILE__
strings in .rdata.

pe_facts() censuses all of it presence-only: path classified
(home-user / CI workspace / absolute / relative / filename),
never echoed; GUID, timestamps, Rich entries, version
values, signer and symbol names never echoed. The original
combination is the witness-divergence census: COFF vs debug
timestamps, PDB path class vs home strings elsewhere, and a
reproducible marker beside a wall-clock timestamp each say
the build story the sharer tells is not the one in the file.
strip_pe_metadata() blanks timestamps, the CodeView
GUID/age/path, PDB-checksum and embedded-PDB payloads, the
Rich header, the COFF symbol table and home-path strings in
place (size-preserving, sections stay valid), masked
SHA-256 proving only blanked ranges changed, facts re-run
on the output. A signed binary is refused: blanking would
silently invalidate the Authenticode signature. Version
resource values, import/export names and overlay bytes are
kept, so they stay named warnings.
"""
import hashlib
import os
import struct
import time

_MAX_SECTIONS = 96
_MAX_DEBUG = 64
_MAX_IMPORTS = 512
_HOME_PATTERNS = (b"C:\\Users\\", b"c:\\users\\", b"/home/",
                  b"/Users/", b"\\Documents and Settings\\")
_VERSION_KEYS = ("CompanyName", "FileDescription",
                 "OriginalFilename", "InternalName",
                 "ProductName", "LegalCopyright", "Comments",
                 "Author", "PrivateBuild", "SpecialBuild")
_STANDARD_SECTIONS = {
    ".text", ".data", ".rdata", ".bss", ".pdata", ".xdata",
    ".reloc", ".idata", ".edata", ".tls", ".CRT", ".rsrc",
    ".debug", ".didat", ".sdata", ".sbss", ".rodata", ".stab",
    ".stabstr", ".gnu_debuglink", ".textbss", ".drectve",
    ".sxdata", ".00cfg", ".gfids", ".giats", ".gljmp",
    ".00cfg", ".retplne", ".voltbl", ".hexpthk", ".apiset",
    ".didata", ".shared", ".ndata", ".PAGE", ".INIT",
}
_MACHINES = {0x14c: "x86", 0x8664: "x64", 0xaa64: "arm64",
             0x1c0: "arm", 0x1c4: "armnt", 0x200: "ia64",
             0x5064: "riscv64", 0x6232: "loongarch64"}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank, "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


class _Image:
    def __init__(self, path):
        self.size = os.path.getsize(path)
        self.f = open(path, "rb")

    def read(self, offset, length):
        if offset < 0 or length < 0 or offset >= self.size:
            return b""
        self.f.seek(offset)
        return self.f.read(min(length, self.size - offset))

    def u16(self, offset):
        b = self.read(offset, 2)
        return struct.unpack("<H", b)[0] if len(b) == 2 else 0

    def u32(self, offset):
        b = self.read(offset, 4)
        return struct.unpack("<I", b)[0] if len(b) == 4 else 0

    def close(self):
        self.f.close()


def _classify_path(path):
    low = path.replace("/", "\\").lower()
    if ("\\users\\" in low or low.startswith("c:\\users")
            or "\\documents and settings\\" in low
            or "\\home\\" in low):
        return "home_user", 4
    if any(k in low for k in ("runner", "github", "gitlab",
                              "jenkins", "azure", "buildkite",
                              "\\a\\", "\\work\\", "circleci",
                              "travis", "appveyor")):
        return "ci_workspace", 2
    if len(path) >= 3 and path[1] == ":" and path[2] in "\\/":
        return "absolute", 3
    if path.startswith("\\\\"):
        return "unc_absolute", 3
    if "\\" in path or "/" in path:
        return "relative", 2
    return "filename_only", 1


def _scan_home(img, patches):
    """Count home-path string occurrences, never echo them."""
    patterns = list(_HOME_PATTERNS)
    patterns += [p.decode("latin1").encode("utf-16-le")
                 for p in _HOME_PATTERNS[:3]]
    count, hits = 0, []
    overlap = max(len(p) for p in patterns)
    at, tail = 0, b""
    while at < img.size:
        chunk = img.read(at, 1024 * 1024)
        if not chunk:
            break
        buf = tail + chunk
        base = at - len(tail)
        for pat in patterns:
            start = 0
            while True:
                i = buf.find(pat, start)
                if i < 0:
                    break
                pos = base + i
                if pos >= at - overlap or not tail:
                    count += 1
                    if len(hits) < 1000:
                        # blank to end of string-ish run
                        end = pos + len(pat)
                        raw = img.read(pos, 260)
                        stop = len(pat)
                        step = 2 if b"\x00" in pat else 1
                        while stop < len(raw):
                            if step == 1 and not (32 <= raw[stop] < 127):
                                break
                            if step == 2 and raw[stop:stop + 2] == b"\x00\x00":
                                break
                            stop += step
                        hits.append((pos, stop))
                start = i + 1
        tail = buf[-overlap:]
        at += len(chunk)
    return count, hits


def _census(path):
    img = _Image(path)
    try:
        leaks, census, patches = {}, {}, []
        head = img.read(0, 64)
        if len(head) < 64 or head[:2] != b"MZ":
            return img.size, None, leaks, census, patches
        pe_off = img.u32(0x3c)
        if pe_off <= 0 or pe_off + 24 > img.size \
                or img.read(pe_off, 4) != b"PE\x00\x00":
            return img.size, None, leaks, census, patches
        coff = pe_off + 4
        machine = img.u16(coff)
        nsec = min(img.u16(coff + 2), _MAX_SECTIONS)
        coff_ts = img.u32(coff + 4)
        symtab_ptr = img.u32(coff + 8)
        nsyms = img.u32(coff + 12)
        opt_size = img.u16(coff + 16)
        chars = img.u16(coff + 18)
        opt = coff + 20
        magic = img.u16(opt)
        census["machine"] = _MACHINES.get(machine, "other")
        census["kind"] = "dll" if chars & 0x2000 else "executable"
        census["sections"] = nsec
        census["format_bits"] = 64 if magic == 0x20b else 32
        linker = img.read(opt + 2, 2)
        if linker.strip(b"\x00"):
            census["linker_version_present"] = True
            _leak(leaks, "linker_version", 1)
            patches.append((opt + 2, 2, b"\x00\x00"))
        # COFF timestamp witness
        witnesses = []
        if coff_ts:
            census["coff_timestamp_present"] = True
            witnesses.append(coff_ts)
            patches.append((coff + 4, 4, b"\x00" * 4))
            if coff_ts > int(time.time()) + 366 * 86400:
                census["coff_timestamp_implausible"] = True
                _leak(leaks, "timestamp_reproducible_hash_like", 1)
            else:
                _leak(leaks, "link_timestamp", 2)
        # data directories
        ndirs_off = opt + (108 if magic == 0x20b else 92)
        dirs_off = opt + (112 if magic == 0x20b else 96)
        ndirs = min(img.u32(ndirs_off), 16)
        dirs = []
        for i in range(ndirs):
            dirs.append((img.u32(dirs_off + i * 8),
                         img.u32(dirs_off + i * 8 + 4)))
        while len(dirs) < 16:
            dirs.append((0, 0))
        dir_names = ("export", "import", "resource", "exception",
                     "certificate", "basereloc", "debug", "arch",
                     "globalptr", "tls", "load_config", "bound_import",
                     "iat", "delay_import", "clr", "reserved")
        census["data_directories"] = sorted(
            dir_names[i] for i, (rva, size) in enumerate(dirs)
            if rva and size)
        if dirs[14][0]:
            census["managed_dotnet"] = True
        checksum = img.u32(opt + 64)
        if checksum:
            census["header_checksum_present"] = True
            patches.append((opt + 64, 4, b"\x00" * 4))
        # sections
        sec_off = opt + opt_size
        sections = []
        unusual = 0
        for i in range(nsec):
            at = sec_off + i * 40
            raw_name = img.read(at, 8).split(b"\x00")[0]
            try:
                name = raw_name.decode("ascii")
            except UnicodeDecodeError:
                name = ""
            vsize, vaddr = img.u32(at + 8), img.u32(at + 12)
            rawsize, rawptr = img.u32(at + 16), img.u32(at + 20)
            sections.append((name, vaddr, max(vsize, rawsize),
                             rawptr, rawsize))
            if name and name not in _STANDARD_SECTIONS:
                unusual += 1
            if name.startswith(".debug") or name in (
                    ".stab", ".stabstr", ".gnu_debuglink"):
                census.setdefault("debug_sections", []).append(name)
                _leak(leaks, "debug_section_present", 3)
        if unusual:
            census["unusual_section_names"] = unusual
            _leak(leaks, "unusual_section_names", 1)

        def rva_off(rva):
            for _n, vaddr, span, rawptr, rawsize in sections:
                if vaddr <= rva < vaddr + max(span, rawsize):
                    return rawptr + (rva - vaddr)
            return rva if rva < img.size else None

        # Rich header witness
        stub = img.read(0, pe_off)
        rich_at = stub.rfind(b"Rich")
        if rich_at > 0 and rich_at + 8 <= pe_off:
            key = struct.unpack("<I", stub[rich_at + 4:rich_at + 8])[0]
            entries, dans = 0, None
            for at in range(rich_at - 4, 0, -4):
                word = struct.unpack("<I", stub[at:at + 4])[0] ^ key
                if word == 0x536e6144:  # DanS
                    dans = at
                    break
                entries += 1
            if dans is not None:
                census["rich_header_entries"] = max(
                    0, (rich_at - dans) // 8 - 1)
                _leak(leaks, "rich_toolchain_header", 2)
                patches.append((dans, rich_at + 8 - dans,
                                b"\x00" * (rich_at + 8 - dans)))
        # debug directory: the PDB witness
        debug_types = []
        pdb_class = None
        if dirs[6][0] and dirs[6][1]:
            base = rva_off(dirs[6][0])
            count = min(dirs[6][1] // 28, _MAX_DEBUG)
            for i in range(count if base is not None else 0):
                at = base + i * 28
                ts, dtype = img.u32(at + 4), img.u32(at + 12)
                dsize, dptr = img.u32(at + 16), img.u32(at + 24)
                debug_types.append(dtype)
                if ts:
                    witnesses.append(ts)
                    patches.append((at + 4, 4, b"\x00" * 4))
                payload = img.read(dptr, min(dsize, 1 << 20)) \
                    if dptr and dsize else b""
                if dtype == 2 and payload[:4] in (b"RSDS", b"NB10"):
                    census["codeview_signature"] = \
                        payload[:4].decode("ascii")
                    if payload[:4] == b"RSDS":
                        guid_age, pdb = payload[4:24], payload[24:]
                    else:
                        guid_age, pdb = payload[4:16], payload[16:]
                    pdb_path = pdb.split(b"\x00")[0].decode(
                        "utf-8", "replace")
                    if guid_age.strip(b"\x00"):
                        census["pdb_guid_present"] = True
                        _leak(leaks, "pdb_guid_correlation", 2)
                    if pdb_path:
                        pdb_class, rank = _classify_path(pdb_path)
                        census["pdb_path_class"] = pdb_class
                        _leak(leaks, "pdb_path_" + pdb_class, rank)
                    if dptr and dsize > 4:
                        patches.append((dptr + 4, dsize - 4,
                                        b"\x00" * (dsize - 4)))
                elif dtype == 17 and payload.strip(b"\x00"):
                    census["embedded_portable_pdb"] = True
                    _leak(leaks, "embedded_portable_pdb", 3)
                    patches.append((dptr, dsize, b"\x00" * dsize))
                elif dtype == 19 and payload.strip(b"\x00"):
                    census["pdb_checksum_present"] = True
                    _leak(leaks, "pdb_checksum_correlation", 2)
                    patches.append((dptr, dsize, b"\x00" * dsize))
                elif dtype == 16:
                    census["reproducible_build_marker"] = True
        if debug_types:
            census["debug_entry_types"] = sorted(set(debug_types))
        # witness divergence: the invented combination
        real = [w for w in witnesses
                if w <= int(time.time()) + 366 * 86400]
        if len(set(real)) > 1:
            census["timestamp_witnesses_disagree"] = len(set(real))
            _leak(leaks, "timestamp_witness_divergence", 2)
        if census.get("reproducible_build_marker") and \
                census.get("coff_timestamp_present") and real:
            _leak(leaks, "reproducible_marker_beside_wall_clock", 2)
        # certificate table (file offset, not RVA)
        cert_end = 0
        if dirs[4][0] and dirs[4][1]:
            census["signed_certificate_bytes"] = dirs[4][1]
            cert_end = dirs[4][0] + dirs[4][1]
            _leak(leaks, "authenticode_signer_certificate", 2)
        # version resource keys, presence only
        if dirs[2][0] and dirs[2][1]:
            base = rva_off(dirs[2][0])
            if base is not None:
                blob = img.read(base, min(dirs[2][1], 4 << 20))
                found = [k for k in _VERSION_KEYS
                         if k.encode("utf-16-le") in blob]
                if found:
                    census["version_resource_keys"] = sorted(found)
                    _leak(leaks, "version_resource_identity", 2)
                    if "Comments" in found or "Author" in found \
                            or "PrivateBuild" in found:
                        _leak(leaks, "version_resource_freetext", 3)
        # imports / exports counts only
        if dirs[1][0]:
            base = rva_off(dirs[1][0])
            n = 0
            while base is not None and n < _MAX_IMPORTS:
                if not img.read(base + n * 20, 20).strip(b"\x00"):
                    break
                n += 1
            if n:
                census["imported_libraries"] = n
        if dirs[0][0]:
            census["export_table_present"] = True
        # legacy COFF symbol table
        if symtab_ptr and nsyms:
            census["coff_symbol_count"] = nsyms
            _leak(leaks, "coff_symbol_table_names", 3)
            end = symtab_ptr + nsyms * 18
            strsize = img.u32(end)
            patches.append((symtab_ptr, min(end + max(strsize, 4),
                                            img.size) - symtab_ptr,
                            b"\x00" * (min(end + max(strsize, 4),
                                           img.size) - symtab_ptr)))
            patches.append((coff + 8, 8, b"\x00" * 8))
        # home-path strings anywhere (assert/__FILE__ residue)
        home_count, home_hits = _scan_home(img, patches)
        if home_count:
            census["home_path_string_occurrences"] = home_count
            _leak(leaks, "home_path_strings", 4)
            for pos, length in home_hits:
                patches.append((pos, length, b"\x00" * length))
        # overlay past sections + certificate
        content_end = max([rawptr + rawsize
                           for _n, _v, _s, rawptr, rawsize
                           in sections] + [cert_end, sec_off])
        if img.size > content_end:
            census["overlay_bytes"] = img.size - content_end
            _leak(leaks, "overlay_appended_bytes", 3)
        # de-overlap patches, keep the widest first
        patches.sort(key=lambda p: -p[1])
        kept = []
        for off, length, blank in patches:
            if length <= 0 or off >= img.size:
                continue
            length = min(length, img.size - off)
            if any(off < k[0] + k[1] and k[0] < off + length
                   for k in kept):
                continue
            kept.append((off, length, blank[:length]))
        return img.size, census, leaks, census, kept
    finally:
        img.close()


def pe_facts(path):
    """PE executable facts, zero models, nothing executed.

    Presence-only census of the build-machine witnesses: PDB
    path class + GUID correlation, embedded Portable PDB,
    PDB checksum, COFF vs debug timestamp divergence, Rich
    toolchain header, version-resource identity keys,
    Authenticode certificate, COFF symbol table, home-path
    strings, overlay bytes; one share_gate. Path, GUID,
    timestamps, version values and signer never echoed."""
    size, census, leaks, _c, _p = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if census is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no MZ + PE signature; nothing "
                            "executed or extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "pe", "size_bytes": size,
        "extension_mismatch": bool(ext) and ext not in (
            "exe", "dll", "sys", "ocx", "scr", "efi", "node",
            "cpl", "drv", "ax", "mui", "winmd"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("overlay_bytes", 0),
        "trailing_kind": "overlay_after_sections"
        if census.get("overlay_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "header/debug/resource census only; code "
                    "and strings are not claimed clean -- "
                    "secrets compiled in stay compiled in",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _masked_hash(path, patches):
    digest = hashlib.sha256()
    ranges = sorted((off, off + length) for off, length, _b in patches)
    with open(path, "rb") as f:
        at = 0
        while True:
            chunk = bytearray(f.read(1024 * 1024))
            if not chunk:
                break
            for start, end in ranges:
                lo, hi = max(start, at), min(end, at + len(chunk))
                if lo < hi:
                    chunk[lo - at:hi - at] = b"\x00" * (hi - lo)
            digest.update(chunk)
            at += len(chunk)
    return digest.digest()


def strip_pe_metadata(path, output_path):
    """Copy a PE blanking build-machine witnesses in place.

    Blanks COFF/debug timestamps, linker version, header
    checksum, CodeView GUID/age/PDB path, PDB-checksum and
    embedded-PDB payloads, Rich header, COFF symbol table
    and home-path strings; size-preserving so every section
    stays valid, masked SHA-256 proving only blanked ranges
    changed, facts re-run on the output. Signed binaries are
    refused (blanking invalidates Authenticode). Version
    resource values, import/export names and overlay bytes
    are kept, so they stay named warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = pe_facts(path)
    if before["format"] != "pe":
        raise ValueError("not a PE executable by signature; "
                         "nothing written")
    if before["metadata_census"].get("signed_certificate_bytes"):
        raise ValueError("signed PE refused: blanking would "
                         "invalidate the Authenticode signature; "
                         "rebuild unsigned or strip then re-sign")
    _size, _census_d, _leaks, _c, patches = _census(path)
    digest_before = _masked_hash(path, patches)
    with open(path, "rb") as src, open(output_path, "wb") as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
    with open(output_path, "r+b") as f:
        for offset, length, blank in patches:
            f.seek(offset)
            f.write(blank)
    identical = digest_before == _masked_hash(output_path, patches) \
        and os.path.getsize(output_path) == os.path.getsize(path)
    blanked = {"link_timestamp", "timestamp_reproducible_hash_like",
               "timestamp_witness_divergence",
               "reproducible_marker_beside_wall_clock",
               "linker_version", "rich_toolchain_header",
               "pdb_guid_correlation", "pdb_checksum_correlation",
               "embedded_portable_pdb", "coff_symbol_table_names",
               "home_path_strings"}
    dropped = sorted((set(before["metadata_leaks"]) & blanked)
                     | {k for k in before["metadata_leaks"]
                        if k.startswith("pdb_path_")}) if patches else []
    warnings = []
    if "version_resource_identity" in before["metadata_leaks"]:
        warnings.append("version resource values kept (company/"
                        "original filename/comments) -- rebuild "
                        "without them to remove")
    if "overlay_appended_bytes" in before["metadata_leaks"]:
        warnings.append("overlay bytes after sections kept "
                        "(size-preserving strip) -- inspect "
                        "before sharing")
    if "debug_section_present" in before["metadata_leaks"]:
        warnings.append("debug sections kept -- strip symbols "
                        "at build time")
    warnings.append("compiled-in strings/secrets are not "
                    "cleaned by blanking headers")
    after = pe_facts(output_path)
    verdict = ("clean" if after["share_gate"] in (
        "clean_to_share", "share_with_note") and identical
        and not warnings[:-1] else "inspect_output")
    return {"verdict": verdict, "payload_identical": identical,
            "properties_dropped": dropped,
            "share_gate_before": before["share_gate"],
            "share_gate_after": after["share_gate"],
            "leaks_before": before["metadata_leaks"],
            "leaks_after": after["metadata_leaks"],
            "warnings": warnings}
