"""One share gate for any file: sniff the magic, route to the mirror.

Every container mirror in this package answers the same question --
"what does this file reveal about its maker, and may I share it?" --
but each had its own command, so the caller had to know the format
before asking whether the file was safe to send. That is backwards:
the files that bite are the ones whose name lies about their contents.

``share_check(path)`` reads the magic bytes (never the extension),
routes to the matching zero-model census (image / audio / video /
ZIP / TAR / SQLite / font / 7z / RAR / ISO / ELF / PE / Mach-O /
Debian / RPM / document), and normalises every mirror's ``share_gate``
into one verdict vocabulary:

- ``clean_to_share``        census found nothing to flag
- ``share_with_note``       minor witnesses only (or content the
                            census cannot judge, named as such)
- ``inspect_before_sharing`` leaks to strip or unknowns to resolve
- ``do_not_share_as_is``    the census says no
- ``unknown_inspect_first`` format not recognised -- never "clean"

A lying extension (``photo.jpg`` that is really an ELF binary)
escalates the verdict to at least ``inspect_before_sharing`` and is
named in ``reasons``. Unknown and empty files are never clean.
Nothing is extracted, executed, decoded or echoed: the nested
``facts`` are the routed mirror's own presence-only census.
"""
import os
import zipfile

_VERDICT_RANK = {"clean_to_share": 0, "share_with_note": 1,
                 "inspect_before_sharing": 2,
                 "unknown_inspect_first": 3,
                 "do_not_share_as_is": 4}

_GATE_VERDICT = {
    "clean_to_share": "clean_to_share",
    "ok_no_trailing_or_leak_found": "clean_to_share",
    "ok": "clean_to_share",
    "share_with_note": "share_with_note",
    "inspect_before_sharing": "inspect_before_sharing",
    "strip_metadata_first": "inspect_before_sharing",
    "inspect_trailing_bytes_first": "inspect_before_sharing",
    "do_not_share_as_is": "do_not_share_as_is",
    "do_not_share_trailing_payload": "do_not_share_as_is",
    "unknown_format_inspect_first": "unknown_inspect_first",
}

# Extension -> families it honestly claims. No entry = no claim
# (.bin, .dat, no extension): the magic decides alone.
_EXT_FAMILIES = {}
for _fam, _exts in {
    "image": "png jpg jpeg gif bmp webp tif tiff avif heic heif",
    "audio": "wav mp3 flac ogg oga m4a m4b aac opus",
    "video": "mp4 mov m4v webm mkv avi",
    "archive": "zip jar war ear apk ipa whl egg",
    "tar": "tar tgz tbz2 txz tzst gz bz2 xz zst",
    "sqlite": "db sqlite sqlite3 db3",
    "font": "ttf otf ttc woff woff2",
    "sevenzip": "7z",
    "rar": "rar",
    "iso": "iso img",
    "elf": "elf so o ko",
    "pe": "exe dll sys ocx scr com",
    "macho": "dylib bundle",
    "deb": "deb",
    "rpm": "rpm",
    "document": ("pdf doc docx xls xlsx ppt pptx odt ods odp epub "
                 "rtf txt md csv json html htm xml"),
}.items():
    for _e in _exts.split():
        _EXT_FAMILIES.setdefault(_e, set()).add(_fam)
# ZIP-container documents and MP4-family audio are honest overlaps.
_EXT_FAMILIES["docx"] = {"document", "archive"}
_EXT_FAMILIES["xlsx"] = {"document", "archive"}
_EXT_FAMILIES["pptx"] = {"document", "archive"}
_EXT_FAMILIES["epub"] = {"document", "archive"}
_EXT_FAMILIES["m4a"] = {"audio", "video"}
_EXT_FAMILIES["m4b"] = {"audio", "video"}
_EXT_FAMILIES["ogg"] = {"audio", "video"}


def _zip_subtype(path):
    """Classify a ZIP by member names (names themselves never leave)."""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    except (zipfile.BadZipFile, OSError, RuntimeError):
        return "zip", "archive"
    lowered = [n.lower() for n in names]
    if any(n.startswith(("word/", "xl/", "ppt/")) for n in lowered):
        return "ooxml", "document"
    if "androidmanifest.xml" in lowered:
        return "apk", "archive"
    if any(n.endswith(".class") for n in lowered):
        return "jar", "archive"
    if "mimetype" in lowered and any(
            n.startswith(("oebps/", "meta-inf/container.xml"))
            for n in lowered):
        return "epub_or_odf", "document"
    return "zip", "archive"


def _sniff(path, head, size):
    """(format, family) from magic bytes; (None, None) if unknown."""
    if size == 0:
        return "empty", None
    if head[32769:32774] == b"CD001" or head[34817:34822] == b"CD001" \
            or head[36865:36870] == b"CD001":
        return "iso9660", "iso"
    if head.startswith(b"!<arch>\n"):
        return "ar", "deb"
    if head.startswith(b"\xed\xab\xee\xdb"):
        return "rpm", "rpm"
    if head.startswith(b"\x7fELF"):
        return "elf", "elf"
    if head[:4] in (b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
                    b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",
                    b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",
                    b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca"):
        # CAFEBABE is also a Java class; the extension disambiguates
        # only here, where the magic itself is genuinely ambiguous.
        if os.path.splitext(str(path))[1].lower() == ".class":
            return "java_class", None
        return "macho", "macho"
    if head.startswith(b"MZ"):
        return "pe", "pe"
    if head.startswith(b"SQLite format 3\x00"):
        return "sqlite", "sqlite"
    if head.startswith(b"7z\xbc\xaf'\x1c"):
        return "7z", "sevenzip"
    if head.startswith((b"Rar!\x1a\x07\x00", b"Rar!\x1a\x07\x01\x00")):
        return "rar", "rar"
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return _zip_subtype(path)
    if b"%PDF-" in head[:1024]:
        return "pdf", "document"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "ole2", "document"
    if head.startswith(b"{\\rtf"):
        return "rtf", "document"
    if head[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf",
                    b"wOFF", b"wOF2", b"typ1"):
        return "font", "font"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image"
    if head[:2] == b"\xff\xd8":
        return "jpeg", "image"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif", "image"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp", "image"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff", "image"
    if head[:2] == b"BM" and size >= 26:
        return "bmp", "image"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav", "audio"
    if head.startswith(b"fLaC"):
        return "flac", "audio"
    if head.startswith(b"OggS"):
        return "ogg", "audio"
    if head.startswith(b"ID3") or (
            len(head) >= 2 and head[0] == 0xFF
            and head[1] & 0xE0 == 0xE0 and head[1] & 0x06):
        return "mp3", "audio"
    if len(head) >= 12 and head[4:8] in (b"ftyp", b"styp"):
        brand = head[8:12]
        if brand[:3] in (b"M4A", b"M4B", b"M4P"):
            return "m4a", "video"   # MP4-family census still applies
        if brand[:4] in (b"avif", b"avis", b"heic", b"heix",
                         b"hevc", b"mif1", b"mif2"):
            return brand.decode("latin1").strip().lower(), "image"
        return "mp4", "video"
    if len(head) >= 8 and head[4:8] in (b"moov", b"mdat", b"free",
                                        b"skip", b"wide", b"pnot"):
        return "mov", "video"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "ebml", "video"
    if head[257:262] == b"ustar" or head.startswith(
            (b"\x1f\x8b", b"\xfd7zXZ\x00", b"BZh",
             b"\x28\xb5\x2f\xfd")):
        return "tar", "tar"
    # Plain text: decodable head, no NUL. Content is not judged --
    # the verdict says so instead of calling text clean.
    sample = head[:4096]
    if sample and b"\x00" not in sample:
        try:
            sample.decode("utf-8")
            return "text", "document"
        except UnicodeDecodeError:
            pass
    return None, None


def _route(family, path):
    """Run the family's census; return (tool_name, facts)."""
    if family == "image":
        from .imaging import image_facts
        return "senses_image_facts", image_facts(path)
    if family == "audio":
        from .audio import audio_facts
        return "senses_audio_facts", audio_facts(path)
    if family == "video":
        from .video import video_facts
        return "senses_video_facts", video_facts(path)
    if family == "archive":
        from .archive import archive_facts
        return "senses_archive_facts", archive_facts(path)
    if family == "tar":
        from .tarball import tar_facts
        return "senses_tar_facts", tar_facts(path)
    if family == "sqlite":
        from .sqlitedb import sqlite_facts
        return "senses_sqlite_facts", sqlite_facts(path)
    if family == "font":
        from .font import font_facts
        return "senses_font_facts", font_facts(path)
    if family == "sevenzip":
        from .sevenzip import sevenzip_facts
        return "senses_sevenzip_facts", sevenzip_facts(path)
    if family == "rar":
        from .rar import rar_facts
        return "senses_rar_facts", rar_facts(path)
    if family == "iso":
        from .iso9660 import iso_facts
        return "senses_iso_facts", iso_facts(path)
    if family == "elf":
        from .elf import elf_facts
        return "senses_elf_facts", elf_facts(path)
    if family == "pe":
        from .pe import pe_facts
        return "senses_pe_facts", pe_facts(path)
    if family == "macho":
        from .macho import macho_facts
        return "senses_macho_facts", macho_facts(path)
    if family == "deb":
        from .deb import deb_facts
        return "senses_deb_facts", deb_facts(path)
    if family == "rpm":
        from .rpm import rpm_facts
        return "senses_rpm_facts", rpm_facts(path)
    from .docfacts import document_facts
    return "senses_document_facts", document_facts(path)


_SEVERE_ISSUE = ("do_not", "macro", "bomb", "launch_action",
                 "active_content", "traversal", "credential_leak")


def _document_verdict(facts):
    issues = facts.get("issues") or []
    if any(any(s in issue for s in _SEVERE_ISSUE) for issue in issues):
        return "do_not_share_as_is"
    if issues or not facts.get("parse_ready"):
        return "inspect_before_sharing"
    # A parse-ready document still carries its own content and core
    # properties; the census cannot call that clean.
    return "share_with_note"


def share_check(path):
    """One honest share verdict for any file, by magic not name.

    Returns detected format/family, the mirror routed to, the
    normalised verdict, the mirror's own share_gate, named reasons
    (leak kinds / document issues, presence-only), whether the
    extension lies, and the full nested census under ``facts``.
    Missing files raise FileNotFoundError; unknown files return
    ``unknown_inspect_first`` -- never a fabricated clean.
    """
    size = os.path.getsize(path)            # missing raises
    with open(path, "rb") as f:
        head = f.read(40000)                # ISO CD001 sits at 32769
    fmt, family = _sniff(path, head, size)
    name = os.path.basename(str(path))
    ext = name.rsplit(".", 1)[1].lower() if "." in name[1:] else None
    claimed = _EXT_FAMILIES.get(ext) if ext else None
    mismatch = bool(claimed and family and family not in claimed)

    if family is None:
        verdict = "unknown_inspect_first"
        reasons = ["empty_file" if fmt == "empty" else
                   "format_not_recognised_by_magic"]
        if claimed:
            reasons.append(f"extension_claims_{sorted(claimed)[0]}"
                           "_but_magic_is_unknown")
            mismatch = True
        return {"path": str(path), "bytes": size,
                "detected_format": fmt, "family": None,
                "routed_to": None, "extension": ext,
                "extension_mismatch": mismatch, "verdict": verdict,
                "share_gate": "unknown_format_inspect_first",
                "reasons": reasons, "facts": None,
                "basis": "magic-byte sniff only; no census exists "
                         "for this format, so nothing is claimed "
                         "clean"}

    tool, facts = _route(family, path)
    gate = facts.get("share_gate")
    if family == "document":
        verdict = _document_verdict(facts)
        reasons = list(facts.get("issues") or [])
        if verdict == "share_with_note":
            reasons.append("document_content_not_judged_by_census")
    else:
        verdict = _GATE_VERDICT.get(gate, "inspect_before_sharing")
        reasons = list(facts.get("metadata_leaks") or [])
    if facts.get("truncated"):
        reasons.append("file_truncated")
        if _VERDICT_RANK[verdict] < _VERDICT_RANK[
                "inspect_before_sharing"]:
            verdict = "inspect_before_sharing"
    if mismatch:
        reasons.append(
            f"extension_claims_{sorted(claimed)[0]}"
            f"_but_magic_is_{family}")
        if _VERDICT_RANK[verdict] < _VERDICT_RANK[
                "inspect_before_sharing"]:
            verdict = "inspect_before_sharing"
    reasons = list(dict.fromkeys(reasons))
    return {"path": str(path), "bytes": size,
            "detected_format": fmt, "family": family,
            "routed_to": tool, "extension": ext,
            "extension_mismatch": mismatch, "verdict": verdict,
            "share_gate": gate, "reasons": reasons, "facts": facts,
            "basis": "magic-byte routing to the family's zero-model "
                     "presence-only census; extension never trusted"}


def share_check_tree(root, max_files=1000):
    """Share-check a whole directory tree: one verdict for the folder.

    The single-file gate answers "may I send this file?"; people
    share folders. Walking is sorted and deterministic, symlinks are
    never followed (a link inside a shared folder can point outside
    it, so each one is named and escalates), hidden files are
    included because sharing a folder shares them too, and hitting
    ``max_files`` truncates honestly: an unscanned remainder can
    never leave the folder "clean". Per-file entries are brief
    (verdict/format/reasons, no nested census) so a big tree stays
    readable; run ``share_check`` on a flagged file for its census.
    """
    if not isinstance(max_files, int) or isinstance(max_files, bool) \
            or max_files < 1:
        raise ValueError("max_files must be a positive integer")
    if os.path.islink(root):
        raise ValueError("root is a symlink; pass the real directory")
    if not os.path.isdir(root):
        raise NotADirectoryError(str(root))
    entries, truncated = [], False
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        # Symlinked dirs: os.walk lists but (followlinks=False) does
        # not descend; name each as an entry instead of ignoring it.
        for name in list(dirnames):
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                if len(entries) >= max_files:
                    truncated = True
                    break
                entries.append({
                    "path": os.path.relpath(full, root),
                    "verdict": "inspect_before_sharing",
                    "detected_format": None, "bytes": None,
                    "reasons": ["symlink_not_followed"]})
                dirnames.remove(name)
        for name in sorted(filenames):
            if len(entries) >= max_files:
                truncated = True
                break
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            if os.path.islink(full):
                entries.append({
                    "path": rel, "verdict": "inspect_before_sharing",
                    "detected_format": None, "bytes": None,
                    "reasons": ["symlink_not_followed"]})
                continue
            try:
                out = share_check(full)
            except OSError:
                entries.append({
                    "path": rel, "verdict": "unknown_inspect_first",
                    "detected_format": None, "bytes": None,
                    "reasons": ["file_unreadable"]})
                continue
            reasons = list(out["reasons"])
            if any(part.startswith(".")
                   for part in rel.split(os.sep)):
                reasons.append("hidden_path_shared_too")
            entries.append({
                "path": rel, "verdict": out["verdict"],
                "detected_format": out["detected_format"],
                "bytes": out["bytes"], "reasons": reasons})
        if truncated:
            break
    summary = {}
    for e in entries:
        summary[e["verdict"]] = summary.get(e["verdict"], 0) + 1
    if not entries:
        verdict, reasons = "share_with_note", ["empty_directory"]
    else:
        verdict = max((e["verdict"] for e in entries),
                      key=lambda v: _VERDICT_RANK[v])
        reasons = []
    if truncated:
        reasons.append("scan_truncated_at_max_files")
        if _VERDICT_RANK[verdict] < _VERDICT_RANK[
                "inspect_before_sharing"]:
            verdict = "inspect_before_sharing"
    return {"root": str(root), "verdict": verdict,
            "files_scanned": len(entries), "truncated": truncated,
            "max_files": max_files, "summary": summary,
            "reasons": reasons, "files": entries,
            "basis": "every file magic-sniffed by share_check; "
                     "symlinks named, never followed; hidden files "
                     "included; truncation never leaves a folder "
                     "clean"}
