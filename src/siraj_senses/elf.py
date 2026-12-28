"""ELF container mirror: the binary names its builder.

A compiled program carries its build machine inside it. DWARF
debug sections (.debug_info/.debug_line/.debug_str) embed the
compilation directory -- usually /home/<username>/... -- plus
every source path. .comment names the exact compiler version,
.GCC.command.line (record-gcc-switches) the full build command
with its paths, .gnu_debuglink the separate debug file's name,
.note.gnu.build-id a fingerprint that joins this binary to
distro debug packages and crash reports, .symtab the local
function/variable names a stripped-looking binary still ships,
DT_RPATH/DT_RUNPATH the builder's library directories, and Go
binaries carry .go.buildinfo (module versions, VCS revision,
build settings) in allocated data no stripper removes. Bytes
past the last segment/section are an overlay nobody listed.
An ET_CORE file is not a program at all: it is a memory dump.

elf_facts() walks the ELF header, program headers, section
headers, notes and dynamic entries manually, presence-only:
paths, usernames, symbol names and ids are classified, never
echoed; nothing executed, nothing extracted. The original
combination is the builder-identity census: home-directory
paths inside debug data outrank the compiler stamp, because
they name a person, and a debuglink/build-id pair ranks as a
join key to the unstripped twin. strip_elf_metadata() blanks
.comment, .GCC.command.line, debug sections, .symtab/.strtab,
the build-id descriptor and the debuglink name in place
(size-preserving, every offset stays valid), allocated
executable sections SHA-256 proven identical, facts re-run on
the output. RPATH/RUNPATH, the interpreter, dynamic symbols,
Go buildinfo and overlay bytes are kept (removing them breaks
or rewrites the program), so they stay named warnings.
ET_CORE is refused: blanking a memory dump is not cleaning it.
"""
import hashlib
import os
import struct

_HOME_PATTERNS = (b"/home/", b"/Users/", b"/root/", b"C:\\Users\\",
                  b"c:\\users\\")
_DEBUG_PREFIXES = (".debug_", ".zdebug_", ".gdb_index",
                   ".gnu_debugdata")
_MAX_SECTIONS = 100000
_MAX_SEGMENTS = 10000
_SCAN_CAP = 64 * 1024 * 1024
_MACHINES = {3: "x86", 40: "arm", 62: "x86-64", 183: "aarch64",
             243: "riscv", 20: "ppc", 21: "ppc64", 8: "mips",
             50: "ia64", 75: "vax", 88: "m88k", 165: "arc",
             164: "xtensa", 195: "arc2", 224: "amdgpu"}
_TYPES = {0: "none", 1: "relocatable", 2: "executable",
          3: "shared_object_or_pie", 4: "core_dump"}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(rank,
                                          "inspect_before_sharing")


def _leak(leaks, kind, rank):
    if rank > leaks.get(kind, -1):
        leaks[kind] = rank


class _Elf:
    def __init__(self, path):
        self.size = os.path.getsize(path)
        with open(path, "rb") as f:
            self.data = f.read(min(self.size, _SCAN_CAP + 4096))
        self.truncated_scan = self.size > len(self.data)

    def slice(self, offset, length):
        if offset < 0 or length < 0 or offset >= len(self.data):
            return b""
        return self.data[offset:offset + length]


def _census(path):
    """Return (size, census|None, leaks, patches, payload_ranges)."""
    elf = _Elf(path)
    data, size = elf.data, elf.size
    if len(data) < 52 or data[:4] != b"\x7fELF":
        return size, None, {}, [], []
    ei_class, ei_data = data[4], data[5]
    if ei_class not in (1, 2) or ei_data not in (1, 2):
        return size, None, {}, [], []
    bits = 64 if ei_class == 2 else 32
    en = "<" if ei_data == 1 else ">"
    leaks, census, patches = {}, {}, []
    census["elf_class"] = bits
    census["endianness"] = "little" if ei_data == 1 else "big"
    census["os_abi"] = data[7]
    if bits == 64:
        if len(data) < 64:
            return size, None, {}, [], []
        (e_type, e_machine) = struct.unpack(en + "HH", data[16:20])
        e_entry, e_phoff, e_shoff = struct.unpack(
            en + "QQQ", data[24:48])
        (e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum,
         e_shstrndx) = struct.unpack(en + "HHHHHH", data[52:64])
    else:
        (e_type, e_machine) = struct.unpack(en + "HH", data[16:20])
        e_entry, e_phoff, e_shoff = struct.unpack(
            en + "III", data[24:36])
        (e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum,
         e_shstrndx) = struct.unpack(en + "HHHHHH", data[40:52])
    census["elf_type"] = _TYPES.get(e_type, "other")
    census["machine"] = _MACHINES.get(e_machine, "other")
    census["entry_point_set"] = bool(e_entry)
    if e_type == 4:
        _leak(leaks, "core_dump_memory_image", 4)
    mode = os.stat(path).st_mode
    census["setuid_or_setgid"] = bool(mode & 0o6000)
    if census["setuid_or_setgid"]:
        _leak(leaks, "setuid_or_setgid_bit", 3)

    # ---- program headers -------------------------------------
    segments = []
    phnum = min(e_phnum, _MAX_SEGMENTS)
    census["segment_count"] = e_phnum
    interp = wx = exec_stack = relro = False
    dynamic_range = None
    declared_end = e_ehsize or (64 if bits == 64 else 52)
    for i in range(phnum):
        off = e_phoff + i * e_phentsize
        raw = elf.slice(off, e_phentsize)
        if len(raw) < (56 if bits == 64 else 32):
            _leak(leaks, "truncated_program_headers", 2)
            break
        if bits == 64:
            p_type, p_flags = struct.unpack(en + "II", raw[:8])
            p_offset, _va, _pa, p_filesz = struct.unpack(
                en + "QQQQ", raw[8:40])
        else:
            p_type, p_offset, _va, _pa, p_filesz = struct.unpack(
                en + "IIIII", raw[:20])
            p_flags = struct.unpack(en + "I", raw[24:28])[0]
        segments.append((p_type, p_flags, p_offset, p_filesz))
        declared_end = max(declared_end, p_offset + p_filesz)
        if p_type == 3:      # PT_INTERP
            interp = True
        elif p_type == 2:    # PT_DYNAMIC
            dynamic_range = (p_offset, p_filesz)
        elif p_type == 0x6474E551:   # PT_GNU_STACK
            exec_stack = bool(p_flags & 1)
        elif p_type == 0x6474E552:   # PT_GNU_RELRO
            relro = True
        if p_type == 1 and p_flags & 3 == 3:   # PT_LOAD W+X
            wx = True
    census["has_interpreter"] = interp
    census["executable_stack"] = exec_stack
    census["gnu_relro"] = relro
    census["writable_executable_segment"] = wx
    if exec_stack:
        _leak(leaks, "executable_stack", 2)
    if wx:
        _leak(leaks, "writable_executable_segment", 2)

    # ---- section headers -------------------------------------
    sections = []   # (name, type, flags, offset, size)
    shnum = e_shnum
    if e_shoff and e_shentsize:
        # Extended numbering: real count in section[0].sh_size.
        first = elf.slice(e_shoff, e_shentsize)
        if shnum == 0 and len(first) >= (64 if bits == 64 else 40):
            shnum = struct.unpack(
                en + ("Q" if bits == 64 else "I"),
                first[32:40] if bits == 64 else first[20:24])[0]
        shnum = min(shnum, _MAX_SECTIONS)
    census["section_count"] = shnum if e_shoff else 0
    raw_sections = []
    for i in range(shnum if e_shoff else 0):
        off = e_shoff + i * e_shentsize
        raw = elf.slice(off, e_shentsize)
        if len(raw) < (64 if bits == 64 else 40):
            _leak(leaks, "truncated_section_headers", 2)
            break
        if bits == 64:
            name_idx, s_type = struct.unpack(en + "II", raw[:8])
            s_flags, _addr, s_off, s_size = struct.unpack(
                en + "QQQQ", raw[8:40])
        else:
            name_idx, s_type, s_flags, _addr, s_off, s_size = \
                struct.unpack(en + "IIIIII", raw[:24])
        raw_sections.append((name_idx, s_type, s_flags, s_off,
                             s_size))
        if s_type != 8:      # not SHT_NOBITS
            declared_end = max(declared_end, s_off + s_size)
    if e_shoff:
        declared_end = max(declared_end,
                           e_shoff + shnum * e_shentsize)
    shstr = b""
    if 0 < e_shstrndx < len(raw_sections):
        _n, _t, _f, o, s = raw_sections[e_shstrndx]
        shstr = elf.slice(o, min(s, 16 * 1024 * 1024))
    for name_idx, s_type, s_flags, s_off, s_size in raw_sections:
        name = ""
        if 0 <= name_idx < len(shstr):
            end = shstr.find(b"\x00", name_idx)
            name = shstr[name_idx:end if end >= 0 else None] \
                .decode("utf-8", "replace")
        sections.append((name, s_type, s_flags, s_off, s_size))
    census["has_section_headers"] = bool(sections)
    if not sections and e_type in (2, 3):
        census["section_headers_absent"] = True
        _leak(leaks, "no_section_headers_not_censused", 1)

    payload = []   # allocated executable section ranges
    debug_bytes = home_hits = 0
    names = [s[0] for s in sections]
    census["debug_sections"] = sorted(
        {n for n in names if n.startswith(_DEBUG_PREFIXES)})
    census["has_symtab"] = any(n == ".symtab" and sz and elf.slice(o, min(sz, _SCAN_CAP)).strip(b"\x00") for n, _t, _f, o, sz in sections)
    census["has_dynsym"] = ".dynsym" in names
    for name, s_type, s_flags, s_off, s_size in sections:
        if s_flags & 0x2 and s_flags & 0x4 and s_type != 8:
            payload.append((s_off, s_size))   # SHF_ALLOC|EXECINSTR
        body = elf.slice(s_off, min(s_size, _SCAN_CAP)) \
            if s_type != 8 else b""
        if name.startswith(_DEBUG_PREFIXES) and s_size \
                and body.strip(b"\x00"):
            debug_bytes += s_size
            home_hits += sum(body.count(p) for p in _HOME_PATTERNS)
            patches.append((s_off, s_size))
        elif name == ".comment" and body.strip(b"\x00"):
            census["compiler_comment"] = True
            _leak(leaks, "compiler_version_comment", 2)
            patches.append((s_off, s_size))
        elif name == ".GCC.command.line" and body.strip(b"\x00"):
            census["gcc_command_line"] = True
            _leak(leaks, "recorded_build_command_line", 3)
            patches.append((s_off, s_size))
        elif name in (".symtab", ".strtab") and s_size:
            patches.append((s_off, s_size))
        elif name == ".gnu_debuglink" and body.strip(b"\x00"):
            census["gnu_debuglink"] = True
            _leak(leaks, "debuglink_names_debug_file", 3)
            patches.append((s_off, s_size))
        elif name == ".gnu_debugaltlink" and body.strip(b"\x00"):
            census["gnu_debugaltlink"] = True
            _leak(leaks, "debugaltlink_names_debug_file", 3)
            patches.append((s_off, s_size))
        elif name in (".go.buildinfo", ".gopclntab",
                      ".note.go.buildid") and s_size:
            census["go_build_info"] = True
            _leak(leaks, "go_buildinfo_modules_vcs", 2)
        elif name.startswith(".note") and s_size:
            _census_notes(body, en, census, leaks, patches, s_off)
    census["debug_section_bytes"] = debug_bytes
    if debug_bytes:
        _leak(leaks, "dwarf_debug_sections", 3)
    if home_hits:
        census["home_path_hits_in_debug"] = home_hits
        _leak(leaks, "builder_home_path_in_debug", 4)
    if census["has_symtab"]:
        _leak(leaks, "local_symbol_table", 2)
    if census.get("gnu_debuglink") and census.get("build_id"):
        _leak(leaks, "debug_join_key_pair", 3)

    # ---- dynamic entries: RPATH/RUNPATH/SONAME/NEEDED --------
    census["needed_library_count"] = 0
    if dynamic_range:
        _census_dynamic(elf, en, bits, dynamic_range, sections,
                        census, leaks)

    # ---- overlay ---------------------------------------------
    overlay = max(0, size - declared_end) \
        if declared_end <= size else 0
    census["appended_bytes"] = overlay
    if overlay:
        _leak(leaks, "appended_bytes_after_elf", 3)
    if elf.truncated_scan:
        census["scan_truncated"] = True
        _leak(leaks, "scan_truncated_not_censused", 1)
    census.setdefault("compiler_comment", False)
    census.setdefault("gcc_command_line", False)
    census.setdefault("gnu_debuglink", False)
    census.setdefault("build_id", False)
    census.setdefault("go_build_info", False)
    census.setdefault("rpath", False)
    census.setdefault("runpath", False)
    return size, census, leaks, patches, payload


def _census_notes(body, en, census, leaks, patches, base_off):
    at = 0
    while at + 12 <= len(body):
        namesz, descsz, n_type = struct.unpack(
            en + "III", body[at:at + 12])
        if namesz > len(body) or descsz > len(body):
            break
        name = body[at + 12:at + 12 + namesz].rstrip(b"\x00")
        desc_off = at + 12 + ((namesz + 3) & ~3)
        desc = body[desc_off:desc_off + descsz]
        if name == b"GNU" and n_type == 3 and desc.strip(b"\x00"):
            census["build_id"] = True
            census["build_id_bytes"] = descsz
            _leak(leaks, "gnu_build_id_join_key", 2)
            patches.append((base_off + desc_off, descsz))
        elif name == b"GNU" and n_type == 1:
            census["abi_tag"] = True
        elif name == b"GNU" and n_type == 5:
            census["gnu_property"] = True
        elif name not in (b"GNU", b"Linux", b""):
            census["vendor_note"] = True
            _leak(leaks, "vendor_note_present", 1)
        at = desc_off + ((descsz + 3) & ~3)
        if at <= 0:
            break


def _census_dynamic(elf, en, bits, dyn_range, sections, census,
                    leaks):
    off, filesz = dyn_range
    entsz = 16 if bits == 64 else 8
    fmt = en + ("qQ" if bits == 64 else "iI")
    tags = {}
    for i in range(min(filesz // entsz, 100000)):
        raw = elf.slice(off + i * entsz, entsz)
        if len(raw) < entsz:
            break
        tag, val = struct.unpack(fmt, raw)
        if tag == 0:
            break
        tags.setdefault(tag, []).append(val)
    census["needed_library_count"] = len(tags.get(1, []))
    census["has_soname"] = 14 in tags
    # DT_RPATH=15, DT_RUNPATH=29: presence only, paths not echoed.
    if 15 in tags:
        census["rpath"] = True
        _leak(leaks, "dt_rpath_builder_dirs", 3)
    if 29 in tags:
        census["runpath"] = True
        _leak(leaks, "dt_runpath_builder_dirs", 2)
    if tags.get(30, [0])[0] & 0x800:      # DF_STATIC_TLS etc no-op
        pass


def elf_facts(path):
    """ELF container facts, zero models, nothing executed.

    Presence-only census of builder identity: DWARF debug
    sections with home-directory path hits, .comment compiler
    stamp, .GCC.command.line recorded build command, local
    symtab, .gnu_debuglink/.gnu_debugaltlink debug-file names,
    GNU build-id join key, DT_RPATH/DT_RUNPATH builder dirs,
    Go buildinfo, executable stack / W+X segment, setuid bit,
    ET_CORE memory dump, overlay bytes; one share_gate. Paths,
    usernames, symbol names and ids never echoed."""
    size, census, leaks, _patches, _payload = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if census is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no ELF magic/class at offset 0; "
                            "nothing executed or extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "elf", "size_bytes": size,
        "extension_mismatch": ext in ("exe", "dll", "pdf", "zip",
                                      "png", "jpg", "txt", "doc"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("appended_bytes", 0),
        "trailing_kind": "appended_after_declared_elf"
        if census.get("appended_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "header/section/note/dynamic census only; "
                    "code and strings are not scanned, executed "
                    "or claimed clean -- a clean container of "
                    "dirty code still leaks",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _payload_hash(path, ranges):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for offset, length in ranges:
            f.seek(offset)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(remaining, 1024 * 1024))
                if not chunk:
                    break
                digest.update(chunk)
                remaining -= len(chunk)
    return digest.digest()


def strip_elf_metadata(path, output_path):
    """Copy an ELF blanking builder-identity leaks in place.

    Blanks .comment, .GCC.command.line, DWARF debug sections,
    .symtab/.strtab, the build-id descriptor and debuglink
    names; size-preserving so every offset stays valid,
    allocated executable sections SHA-256 proven identical,
    facts re-run on the output. RPATH/RUNPATH, interpreter,
    dynamic symbols, Go buildinfo and overlay bytes are kept,
    so they stay named warnings. ET_CORE refused."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = elf_facts(path)
    if before["format"] != "elf":
        raise ValueError("not an ELF binary by magic; "
                         "nothing written")
    if before["metadata_census"]["elf_type"] == "core_dump":
        raise ValueError("ET_CORE is a memory dump, not a "
                         "program; refusing to blank it -- "
                         "delete it, do not share it")
    _size, _census_d, _leaks, patches, payload = _census(path)
    digest_before = _payload_hash(path, payload)
    with open(path, "rb") as src, open(output_path, "wb") as dst:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
    blanked = {"compiler_version_comment",
               "recorded_build_command_line",
               "dwarf_debug_sections",
               "builder_home_path_in_debug",
               "local_symbol_table",
               "debuglink_names_debug_file",
               "debugaltlink_names_debug_file",
               "gnu_build_id_join_key", "debug_join_key_pair"}
    dropped = []
    with open(output_path, "r+b") as f:
        for offset, length in patches:
            if length <= 0:
                continue
            f.seek(offset)
            f.write(b"\x00" * length)
    if patches:
        dropped = sorted(set(before["metadata_leaks"]) & blanked)
    identical = digest_before == _payload_hash(output_path, payload) \
        and os.path.getsize(output_path) == os.path.getsize(path)
    before_leaks = set(before["metadata_leaks"])
    warnings = []
    if "dt_rpath_builder_dirs" in before_leaks or \
            "dt_runpath_builder_dirs" in before_leaks:
        warnings.append("DT_RPATH/DT_RUNPATH kept (rewriting "
                        "breaks library lookup) -- builder "
                        "directories may still be named")
    if "go_buildinfo_modules_vcs" in before_leaks:
        warnings.append("Go buildinfo kept in allocated data "
                        "(module versions + VCS revision) -- "
                        "rebuild with -buildvcs=false to drop it")
    if "appended_bytes_after_elf" in before_leaks:
        warnings.append("overlay bytes after the declared ELF "
                        "kept (size-preserving strip)")
    if "executable_stack" in before_leaks or \
            "writable_executable_segment" in before_leaks:
        warnings.append("executable-stack / W+X segment kept "
                        "as-is -- hardening is a rebuild flag")
    if before["metadata_census"].get("has_dynsym"):
        warnings.append("dynamic symbols kept (the loader needs "
                        "them) -- exported names still visible")
    warnings.append("code bytes are identical, not cleaned: "
                    "strings in .rodata are not scanned")
    after = elf_facts(output_path)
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
