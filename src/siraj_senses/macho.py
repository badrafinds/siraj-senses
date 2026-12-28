"""Mach-O container mirror: the third executable sibling.

A macOS/iOS binary carries no build timestamp, so it looks
cleaner than its ELF and PE siblings -- but its load commands
are a witness list. LC_UUID is a 128-bit join key: crash
reports carry it, and it matches this exact build to any
.dSYM that ever surfaces, restoring file names and line
numbers. LC_RPATH entries are spelled as the build machine
spelled them, routinely /Users/<name>/... for a locally built
app, handing over the developer's account name. LC_ID_DYLIB
and LC_LOAD_DYLIB install names do the same when a private
framework was linked from a home directory instead of
/usr/lib or /System. LC_SYMTAB keeps local and stab debug
symbols (internal names, source-file records) unless fully
stripped; a __DWARF segment means the debug companion was
merged in. LC_BUILD_VERSION names platform, minimum OS, SDK
and every build tool with its version; LC_SOURCE_VERSION
pins the source revision. LC_CODE_SIGNATURE points at a
SuperBlob whose CodeDirectory holds the signing identity
string and team ID, whose entitlements blob lists what the
app may do (presence counted, keys never echoed), and whose
CMS envelope ties it to an Apple-issued certificate; an
ad-hoc signature beside a team ID, or entitlements with no
CMS envelope, means the signature story was edited. A fat
(universal) binary multiplies every witness per slice, and
slices that disagree -- one signed, one not; one with a
UUID, one without -- say a slice was swapped after signing.
MH_CORE is a memory dump and MH_DSYM is the debug companion
itself; neither is a shareable program. Home-path strings
also survive baked into __cstring assert/__FILE__ residue,
and bytes past the last segment/signature are an overlay
nobody listed.

macho_facts() censuses all of it presence-only: paths
classified (home-user / CI workspace / absolute / loader-
relative / system), never echoed; UUID, identity, team ID,
entitlement keys, symbol and library names never echoed.
The original combination is the slice-and-signature
divergence census across fat slices and inside the
SuperBlob. strip_macho_metadata() blanks the UUID, rpath
strings, symbol/string tables, note/ident/linker-option/
dyld-environment strings and home-path strings in place
(size-preserving, load commands stay valid), masked SHA-256
proving only blanked ranges changed, facts re-run on the
output. A code-signed binary is refused: blanking would
silently invalidate the signature (ad-hoc included -- on
Apple Silicon it is load-bearing). Dylib install names,
build/source versions and overlay bytes are kept, so they
stay named warnings.
"""
import hashlib
import os
import struct

_MAX_CMDS = 512
_MAX_SLICES = 32
_MAX_SYMS_SCAN = 200000
_HOME_PATTERNS = (b"/Users/", b"/home/")
_CPU = {0x01000007: "x86_64", 0x0100000C: "arm64",
        0x0200000C: "arm64_32", 7: "x86", 12: "arm",
        0x01000009: "arm64e"}
_FILETYPES = {1: "object", 2: "executable", 3: "fvmlib",
              4: "core", 5: "preload", 6: "dylib",
              7: "dylinker", 8: "bundle", 9: "dylib_stub",
              10: "dsym", 11: "kext_bundle", 12: "fileset"}
_LC = {"segment": 0x1, "symtab": 0x2, "dysymtab": 0xB,
       "load_dylib": 0xC, "id_dylib": 0xD,
       "load_dylinker": 0xE, "id_dylinker": 0xF,
       "prebound_dylib": 0x10, "ident": 0x9,
       "load_weak_dylib": 0x80000018, "segment_64": 0x19,
       "uuid": 0x1B, "rpath": 0x8000001C,
       "code_signature": 0x1D,
       "reexport_dylib": 0x8000001F, "lazy_load_dylib": 0x20,
       "encryption_info": 0x21, "dyld_environment": 0x27,
       "main": 0x80000028, "source_version": 0x2A,
       "encryption_info_64": 0x2C, "linker_option": 0x2D,
       "note": 0x31, "build_version": 0x32,
       "load_upward_dylib": 0x80000023,
       "sub_framework": 0x12, "sub_umbrella": 0x13,
       "sub_client": 0x14, "sub_library": 0x15}
_STANDARD_SECTIONS = {
    "__text", "__stubs", "__stub_helper", "__cstring",
    "__const", "__data", "__bss", "__common", "__got",
    "__la_symbol_ptr", "__nl_symbol_ptr", "__mod_init_func",
    "__mod_term_func", "__eh_frame", "__unwind_info",
    "__gcc_except_tab", "__objc_methname", "__objc_classname",
    "__objc_methtype", "__objc_classlist", "__objc_catlist",
    "__objc_protolist", "__objc_imageinfo", "__objc_const",
    "__objc_selrefs", "__objc_classrefs", "__objc_superrefs",
    "__objc_ivar", "__objc_data", "__cfstring", "__swift5_"
    "types", "__swift5_proto", "__swift5_typeref",
    "__swift5_fieldmd", "__swift5_assocty", "__swift5_capture",
    "__swift5_reflstr", "__info_plist", "__launchd_plist",
    "__entitlements", "__sdata", "__sbss", "__thread_vars",
    "__thread_data", "__thread_bss", "__auth_got",
    "__auth_ptr", "__const_got", "__data_const",
}


def _gate(rank):
    return {0: "clean_to_share", 1: "share_with_note",
            2: "inspect_before_sharing",
            3: "do_not_share_as_is",
            4: "do_not_share_as_is"}.get(
                rank, "inspect_before_sharing")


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

    def close(self):
        self.f.close()


def _classify_path(path):
    if path.startswith(("/Users/", "/home/")):
        return "home_user", 4
    low = path.lower()
    if any(k in low for k in ("runner", "github", "gitlab",
                              "jenkins", "buildkite",
                              "circleci", "travis", "xcode-cloud",
                              "/deriveddata/")):
        return "ci_workspace", 2
    if path.startswith(("@loader_path", "@executable_path",
                        "@rpath")):
        return "loader_relative", 1
    if path.startswith(("/usr/lib/", "/System/",
                        "/usr/local/lib/")):
        return "system", 0
    if path.startswith("/"):
        return "absolute", 3
    return "relative", 2


def _scan_home(img):
    count, hits = 0, []
    overlap = max(len(p) for p in _HOME_PATTERNS)
    at, tail = 0, b""
    while at < img.size:
        chunk = img.read(at, 1024 * 1024)
        if not chunk:
            break
        buf = tail + chunk
        base = at - len(tail)
        for pat in _HOME_PATTERNS:
            start = 0
            while True:
                i = buf.find(pat, start)
                if i < 0:
                    break
                pos = base + i
                if pos >= at - overlap or not tail:
                    count += 1
                    if len(hits) < 1000:
                        raw = img.read(pos, 512)
                        stop = len(pat)
                        while stop < len(raw) and \
                                32 <= raw[stop] < 127:
                            stop += 1
                        hits.append((pos, stop))
                start = i + 1
        tail = buf[-overlap:]
        at += len(chunk)
    return count, hits


def _cstr(img, offset, limit=1024):
    raw = img.read(offset, limit)
    return raw.split(b"\x00")[0].decode("utf-8", "replace")


def _signature(img, base, dataoff, datasize, census, leaks):
    """SuperBlob census, presence-only, big-endian throughout."""
    blob = img.read(base + dataoff, min(datasize, 8 << 20))
    if len(blob) < 12:
        census["code_signature_malformed"] = True
        _leak(leaks, "code_signature_malformed", 2)
        return
    magic, _length, count = struct.unpack(">III", blob[:12])
    if magic != 0xFADE0CC0 or count > 64:
        census["code_signature_malformed"] = True
        _leak(leaks, "code_signature_malformed", 2)
        return
    census["code_signature_blobs"] = count
    slots = {}
    for i in range(count):
        at = 12 + i * 8
        if at + 8 > len(blob):
            break
        slot, off = struct.unpack(">II", blob[at:at + 8])
        slots[slot] = off
    adhoc = team = entitlements = cms = False
    if 0 in slots:  # CodeDirectory
        at = slots[0]
        if at + 44 <= len(blob):
            cd_magic, _l, version, flags = struct.unpack(
                ">IIII", blob[at:at + 16])
            if cd_magic == 0xFADE0C02:
                ident_off = struct.unpack(
                    ">I", blob[at + 20:at + 24])[0]
                if ident_off and blob[at + ident_off:
                                      at + ident_off + 1] \
                        .strip(b"\x00"):
                    census["signing_identity_present"] = True
                    _leak(leaks, "signing_identity", 2)
                adhoc = bool(flags & 0x2)
                census["signature_adhoc"] = adhoc
                if flags & 0x10000:
                    census["hardened_runtime"] = True
                if version >= 0x20200 and at + 52 <= len(blob):
                    team_off = struct.unpack(
                        ">I", blob[at + 48:at + 52])[0]
                    if team_off and blob[at + team_off:
                                         at + team_off + 1] \
                            .strip(b"\x00"):
                        team = True
                        census["team_id_present"] = True
                        _leak(leaks, "signing_team_id", 2)
    if 5 in slots or 7 in slots:  # entitlements / DER form
        entitlements = True
        census["entitlements_present"] = True
        _leak(leaks, "entitlements_blob", 2)
        at = slots.get(5)
        if at is not None and at + 8 <= len(blob):
            keys = blob[at:].count(b"com.apple.")
            if keys:
                census["entitlement_key_occurrences"] = keys
    if 0x10000 in slots:  # CMS envelope
        cms = True
        census["cms_signature_present"] = True
        _leak(leaks, "cms_certificate_envelope", 2)
    if 2 in slots:
        census["designated_requirement_present"] = True
    # signature-story divergence: the invented combination
    if adhoc and team:
        census["adhoc_signature_beside_team_id"] = True
        _leak(leaks, "signature_story_divergence", 2)
    if entitlements and not cms and not adhoc:
        census["entitlements_without_cms"] = True
        _leak(leaks, "signature_story_divergence", 2)


def _slice(img, base, leaks, patches, protected):
    """Census one thin slice at base; returns census or None."""
    head = img.read(base, 32)
    if len(head) < 28:
        return None
    magic = head[:4]
    if magic == b"\xcf\xfa\xed\xfe":
        endian, bits = "<", 64
    elif magic == b"\xfe\xed\xfa\xcf":
        endian, bits = ">", 64
    elif magic == b"\xce\xfa\xed\xfe":
        endian, bits = "<", 32
    elif magic == b"\xfe\xed\xfa\xce":
        endian, bits = ">", 32
    else:
        return None

    def u32(off):
        b = img.read(base + off, 4)
        return struct.unpack(endian + "I", b)[0] \
            if len(b) == 4 else 0

    def u64(off):
        b = img.read(base + off, 8)
        return struct.unpack(endian + "Q", b)[0] \
            if len(b) == 8 else 0

    census = {"format_bits": bits,
              "cpu": _CPU.get(u32(4), "other"),
              "kind": _FILETYPES.get(u32(12), "other")}
    ncmds = min(u32(16), _MAX_CMDS)
    census["load_commands"] = u32(16)
    if census["kind"] == "core":
        _leak(leaks, "core_memory_dump", 4)
    elif census["kind"] == "dsym":
        _leak(leaks, "dsym_debug_companion", 3)
    elif census["kind"] == "object":
        _leak(leaks, "relocatable_object", 2)
    at = 32 if bits == 64 else 28
    content_end = at
    dylibs = nonstandard = 0
    for _ in range(ncmds):
        cmd, cmdsize = u32(at), u32(at + 4)
        if cmdsize < 8 or at + cmdsize > img.size:
            census["load_command_malformed"] = True
            _leak(leaks, "load_command_malformed", 2)
            break
        name = next((k for k, v in _LC.items() if v == cmd),
                    None)
        if name in ("segment", "segment_64"):
            seg64 = name == "segment_64"
            segname = img.read(base + at + 8, 16) \
                .split(b"\x00")[0].decode("ascii", "replace")
            if seg64:
                fileoff, filesize = u64(at + 40), u64(at + 48)
                nsects, sect_at, sect_size = \
                    u32(at + 64), at + 72, 80
            else:
                fileoff, filesize = u32(at + 32), u32(at + 36)
                nsects, sect_at, sect_size = \
                    u32(at + 48), at + 56, 68
            content_end = max(content_end, fileoff + filesize)
            if segname == "__DWARF":
                census["dwarf_segment_present"] = True
                _leak(leaks, "dwarf_debug_segment", 3)
            unusual = census.get("unusual_section_names", 0)
            for s in range(min(nsects, 256)):
                sat = sect_at + s * sect_size
                sect = img.read(base + sat, 16) \
                    .split(b"\x00")[0].decode("ascii", "replace")
                if sect.startswith("__debug") or \
                        sect in ("__zdebug_info",):
                    census.setdefault("debug_sections", [])
                    if sect not in census["debug_sections"]:
                        census["debug_sections"].append(sect)
                    _leak(leaks, "debug_section_present", 3)
                elif sect and sect not in _STANDARD_SECTIONS:
                    unusual += 1
            if unusual:
                census["unusual_section_names"] = unusual
                _leak(leaks, "unusual_section_names", 1)
        elif name == "uuid":
            if img.read(base + at + 8, 16).strip(b"\x00"):
                census["uuid_present"] = True
                _leak(leaks, "uuid_dsym_correlation", 2)
                patches.append((base + at + 8, 16, b"\x00" * 16))
        elif name == "rpath":
            off = u32(at + 8)
            path = _cstr(img, base + at + off, cmdsize)
            if path:
                cls, rank = _classify_path(path)
                census.setdefault("rpath_classes", [])
                if cls not in census["rpath_classes"]:
                    census["rpath_classes"].append(cls)
                _leak(leaks, "rpath_" + cls, rank)
                patches.append((base + at + off,
                                min(len(path), cmdsize - off),
                                b"\x00" * min(len(path),
                                              cmdsize - off)))
        elif name in ("id_dylib", "load_dylib",
                      "load_weak_dylib", "reexport_dylib",
                      "lazy_load_dylib", "load_upward_dylib"):
            off = u32(at + 8)
            path = _cstr(img, base + at + off, cmdsize)
            dylibs += 1
            protected.append((base + at + off,
                              min(len(path), cmdsize - off)))
            if path:
                cls, rank = _classify_path(path)
                if cls not in ("system", "loader_relative"):
                    nonstandard += 1
                    _leak(leaks, "dylib_install_name_" + cls,
                          max(rank, 2))
                if name == "id_dylib":
                    census["id_dylib_class"] = cls
            if u32(at + 12):  # dylib timestamp witness
                census["dylib_timestamp_present"] = True
        elif name in ("id_dylinker", "load_dylinker",
                      "dyld_environment", "sub_framework",
                      "sub_umbrella", "sub_client",
                      "sub_library"):
            off = u32(at + 8)
            path = _cstr(img, base + at + off, cmdsize)
            if path:
                cls, rank = _classify_path(path)
                if name == "dyld_environment":
                    census["dyld_environment_present"] = True
                    _leak(leaks, "dyld_environment_string", 2)
                    patches.append(
                        (base + at + off,
                         min(len(path), cmdsize - off),
                         b"\x00" * min(len(path),
                                       cmdsize - off)))
                elif cls not in ("system", "loader_relative"):
                    _leak(leaks, name + "_" + cls, max(rank, 2))
        elif name == "symtab":
            symoff, nsyms = u32(at + 8), u32(at + 12)
            stroff, strsize = u32(at + 16), u32(at + 20)
            if nsyms:
                census["symbol_count"] = nsyms
                _leak(leaks, "symbol_table_names", 3)
                entry = 16 if bits == 64 else 12
                stab = 0
                for i in range(min(nsyms, _MAX_SYMS_SCAN)):
                    t = img.read(base + symoff + i * entry + 4, 1)
                    if t and t[0] & 0xE0:
                        stab += 1
                if stab:
                    census["stab_debug_symbols"] = stab
                    _leak(leaks, "stab_debug_symbols", 3)
                content_end = max(content_end, stroff + strsize,
                                  symoff + nsyms * entry)
                patches.append((base + symoff, nsyms * entry,
                                b"\x00" * (nsyms * entry)))
                if strsize:
                    patches.append((base + stroff, strsize,
                                    b"\x00" * strsize))
                patches.append((base + at + 8, 16, b"\x00" * 16))
        elif name == "dysymtab":
            nlocal = u32(at + 12)
            if nlocal:
                census["local_symbol_count"] = nlocal
                _leak(leaks, "local_symbol_names", 3)
        elif name == "code_signature":
            dataoff, datasize = u32(at + 8), u32(at + 12)
            census["signed"] = True
            census["code_signature_bytes"] = datasize
            _leak(leaks, "code_signature", 2)
            content_end = max(content_end, dataoff + datasize)
            _signature(img, base, dataoff, datasize,
                       census, leaks)
        elif name in ("encryption_info", "encryption_info_64"):
            if u32(at + 16):
                census["encrypted_region"] = True
                _leak(leaks, "encrypted_not_censused", 2)
        elif name == "build_version":
            census["build_version_present"] = True
            census["build_tool_count"] = u32(at + 20)
            _leak(leaks, "build_version_toolchain", 1)
        elif name == "source_version":
            if u64(at + 8):
                census["source_version_present"] = True
                _leak(leaks, "source_version_revision", 1)
        elif name == "note":
            owner = img.read(base + at + 8, 16) \
                .split(b"\x00")[0]
            if owner.strip(b"\x00"):
                census["note_owner_present"] = True
                _leak(leaks, "note_owner_string", 2)
                patches.append((base + at + 8, 16, b"\x00" * 16))
            content_end = max(content_end,
                              u64(at + 24) + u64(at + 32))
        elif name == "ident":
            census["ident_present"] = True
            _leak(leaks, "ident_string", 2)
            patches.append((base + at + 8, cmdsize - 8,
                            b"\x00" * (cmdsize - 8)))
        elif name == "linker_option":
            census["linker_option_count"] = u32(at + 8)
            _leak(leaks, "linker_option_strings", 1)
            patches.append((base + at + 12, cmdsize - 12,
                            b"\x00" * (cmdsize - 12)))
        at += cmdsize
    if dylibs:
        census["dylib_commands"] = dylibs
    if nonstandard:
        census["nonstandard_install_names"] = nonstandard
    census["_content_end"] = base + content_end
    return census


def _census(path):
    img = _Image(path)
    try:
        leaks, patches, protected = {}, [], []
        head = img.read(0, 8)
        slices = []
        if head[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            fat64 = head[3] == 0xBF
            n = min(struct.unpack(">I", head[4:8])[0],
                    _MAX_SLICES) if len(head) == 8 else 0
            for i in range(n):
                if fat64:
                    raw = img.read(8 + i * 32, 32)
                    if len(raw) < 32:
                        break
                    off = struct.unpack(">Q", raw[8:16])[0]
                else:
                    raw = img.read(8 + i * 20, 20)
                    if len(raw) < 20:
                        break
                    off = struct.unpack(">I", raw[8:12])[0]
                c = _slice(img, off, leaks, patches, protected)
                if c:
                    slices.append(c)
            if not slices:
                return img.size, None, leaks, patches
            census = {"fat": True, "slice_count": len(slices),
                      "slices": slices}
        else:
            c = _slice(img, 0, leaks, patches, protected)
            if c is None:
                return img.size, None, leaks, patches
            census = c
            slices = [c]
        # slice divergence: the invented combination
        if len(slices) > 1:
            for key, label in (("signed", "signed"),
                               ("uuid_present", "uuid"),
                               ("encrypted_region", "encrypted")):
                vals = {bool(s.get(key)) for s in slices}
                if len(vals) > 1:
                    census.setdefault("slice_divergence", [])
                    census["slice_divergence"].append(label)
                    _leak(leaks, "fat_slice_divergence", 2)
            kinds = {s["kind"] for s in slices}
            if len(kinds) > 1:
                census.setdefault("slice_divergence", [])
                census["slice_divergence"].append("kind")
                _leak(leaks, "fat_slice_divergence", 2)
        if any(s.get("signed") and not s.get("uuid_present")
               for s in slices):
            census["signed_without_uuid"] = True
            _leak(leaks, "signed_without_uuid", 1)
        home_count, home_hits = _scan_home(img)
        if home_count:
            census["home_path_string_occurrences"] = home_count
            _leak(leaks, "home_path_strings", 4)
            for pos, length in home_hits:
                if any(pos < q[0] + q[1] and q[0] < pos + length
                       for q in protected):
                    continue  # install name: kept + warned
                patches.append((pos, length, b"\x00" * length))
        content_end = max(s.pop("_content_end") for s in slices)
        if img.size > content_end:
            census["overlay_bytes"] = img.size - content_end
            _leak(leaks, "overlay_appended_bytes", 3)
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
        return img.size, census, leaks, kept
    finally:
        img.close()


def macho_facts(path):
    """Mach-O executable facts, zero models, nothing executed.

    Presence-only census of the load-command witnesses:
    LC_UUID dSYM join key, rpath/install-name path classes,
    symbol/stab/local names, __DWARF segment, build/source
    versions, code-signature identity/team/entitlements/CMS
    with signature-story divergence, fat-slice divergence,
    core/dSYM kinds, home-path strings, overlay bytes; one
    share_gate. Paths, UUID, identity, team ID, entitlement
    keys and symbol/library names never echoed."""
    size, census, leaks, _p = _census(path)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if census is None:
        return {"format": "unknown", "size_bytes": size,
                "share_gate": "unknown_format_inspect_first",
                "metadata_leaks": [], "trailing_bytes": None,
                "boundary": "no Mach-O magic (thin or fat); "
                            "nothing executed or extracted"}
    rank = max(leaks.values(), default=0)
    facts = {
        "format": "macho", "size_bytes": size,
        "extension_mismatch": ext in (
            "exe", "dll", "elf", "so", "jpg", "png", "pdf",
            "zip", "txt"),
        "metadata_census": census,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": rank,
        "trailing_bytes": census.get("overlay_bytes", 0),
        "trailing_kind": "overlay_after_segments"
        if census.get("overlay_bytes") else None,
        "share_gate": _gate(rank),
        "boundary": "load-command/signature census only; code "
                    "and strings are not claimed clean -- "
                    "secrets compiled in stay compiled in",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


def _masked_hash(path, patches):
    digest = hashlib.sha256()
    ranges = sorted((off, off + length) for off, length, _b
                    in patches)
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


def strip_macho_metadata(path, output_path):
    """Copy a Mach-O blanking load-command witnesses in place.

    Blanks LC_UUID, rpath strings, symbol/string tables,
    note-owner/ident/linker-option/dyld-environment strings
    and home-path strings; size-preserving so every load
    command stays valid, masked SHA-256 proving only blanked
    ranges changed, facts re-run on the output. Code-signed
    binaries (ad-hoc included) and core dumps are refused.
    Dylib install names, build/source versions and overlay
    bytes are kept, so they stay named warnings."""
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip: output must differ")
    before = macho_facts(path)
    if before["format"] != "macho":
        raise ValueError("not a Mach-O executable by magic; "
                         "nothing written")
    census = before["metadata_census"]
    slices = census.get("slices", [census])
    if any(s.get("signed") for s in slices):
        raise ValueError("code-signed Mach-O refused: blanking "
                         "would invalidate the signature; strip "
                         "then re-sign, or rebuild unsigned")
    if any(s.get("kind") == "core" for s in slices):
        raise ValueError("MH_CORE memory dump refused: it is "
                         "process memory, not a program")
    _size, _c, _leaks, patches = _census(path)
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
    blanked = {"uuid_dsym_correlation", "symbol_table_names",
               "stab_debug_symbols", "local_symbol_names",
               "note_owner_string", "ident_string",
               "linker_option_strings",
               "dyld_environment_string", "home_path_strings"}
    dropped = sorted((set(before["metadata_leaks"]) & blanked)
                     | {k for k in before["metadata_leaks"]
                        if k.startswith("rpath_")}) if patches else []
    warnings = []
    if any(k.startswith("dylib_install_name_")
           for k in before["metadata_leaks"]):
        warnings.append("dylib install names kept (blanking "
                        "breaks loading) -- relink with "
                        "@rpath/@loader_path names")
    if "build_version_toolchain" in before["metadata_leaks"] \
            or "source_version_revision" in before["metadata_leaks"]:
        warnings.append("build/source version kept -- rebuild "
                        "to change the toolchain story")
    if "overlay_appended_bytes" in before["metadata_leaks"]:
        warnings.append("overlay bytes after segments kept "
                        "(size-preserving strip) -- inspect "
                        "before sharing")
    if "dwarf_debug_segment" in before["metadata_leaks"] \
            or "debug_section_present" in before["metadata_leaks"]:
        warnings.append("debug segment/sections kept -- strip "
                        "symbols at build time (dsymutil -s)")
    warnings.append("compiled-in strings/secrets are not "
                    "cleaned by blanking load commands")
    after = macho_facts(output_path)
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
