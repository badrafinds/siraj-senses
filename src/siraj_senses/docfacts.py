"""Document container facts -- pure stdlib, before any parser runs.

Why: eyes and ears got zero-model facts (image_facts, audio_facts);
documents were handed straight to MarkItDown. But most document
failures -- and every document attack -- are decided by the
container before a parser touches content: an encrypted PDF, a
macro-enabled workbook renamed .xlsx, a zip-bomb DOCX whose central
directory already claims 200 GiB unpacked, a PDF with /JavaScript +
/OpenAction, an OLE .doc wearing a .docx name. Extensions lie; magic
bytes and the container index do not.

document_facts reads only what the container honestly proves:
magic-vs-extension, PDF version/revisions/encryption/page-tree
count/raw active-content names, ZIP central directory (never
extracts; entry sizes are claims read from the index), OOXML/EPUB
kind from tell-tale members, macro parts, traversal/duplicate/
encrypted entries, compression-ratio bomb shape, capped core
properties, plain-text encoding/line facts. Absence is never
claimed as safety: compressed object streams can hide PDF names
and a clean central directory proves nothing about entry content,
so the scan basis is named in every verdict.
"""
import codecs
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

_OLE2 = bytes.fromhex("d0cf11e0a1b11ae1")
_CORE_CAP = 256 * 1024          # core.xml read cap, bytes uncompressed
_BOMB_RATIO = 100               # normal OOXML compresses ~5-20x
_BOMB_BYTES = 50 * 1024 * 1024  # ...and a bomb claims real size
_EXT_KIND = {".pdf": "pdf", ".docx": "docx", ".docm": "docx",
             ".xlsx": "xlsx", ".xlsm": "xlsx", ".pptx": "pptx",
             ".pptm": "pptx", ".epub": "epub", ".odt": "odf",
             ".ods": "odf", ".odp": "odf", ".zip": "zip",
             ".doc": "ole2", ".xls": "ole2", ".ppt": "ole2",
             ".rtf": "rtf", ".txt": "text", ".md": "text",
             ".csv": "text", ".html": "text", ".htm": "text",
             ".json": "text", ".xml": "text"}
_PDF_ACTIVE = [b"/JavaScript", b"/JS", b"/OpenAction", b"/AA",
               b"/Launch", b"/EmbeddedFile", b"/RichMedia",
               b"/SubmitForm", b"/GoToR", b"/GoToE", b"/ImportData"]
# PDF action ladder, mirror of the OOXML fetch-on-open ladder:
# the same /URI is a normal hyperlink on click and a no-click
# phish under /OpenAction, so type alone never decides -- type
# x trigger does. /Launch runs a program, /SubmitForm posts
# whatever the form holds, /GoToR opens a remote document,
# /JavaScript runs in the reader; /GoTo and /Named are plain
# navigation and stay benign. PDF names may hex-escape any
# character (/J#61vaScript is /JavaScript to every reader), so
# a raw-name scan that skips deobfuscation is evadable by
# construction -- pdfid-style normalisation is part of the scan.
_PDF_ACTIONS = ("JavaScript", "Launch", "URI", "SubmitForm",
                "GoToR", "GoToE", "ImportData", "Rendition",
                "Movie", "Sound", "Named", "GoTo")
_PDF_NAME_TOKEN = re.compile(rb"/[^\s<>\[\]{}/%()]*"
                             rb"#[0-9A-Fa-f]{2}[^\s<>\[\]{}/%()]*")


def _deobfuscate_pdf_names(buf):
    def fix(m):
        return re.sub(rb"#([0-9A-Fa-f]{2})",
                      lambda h: bytes([int(h.group(1), 16)]),
                      m.group(0))
    return _PDF_NAME_TOKEN.sub(fix, buf)


_PDF_CENSUS = {  # raw-name census: scanned-vs-text routing signals
    "font_objects": rb"/Type\s*/Font(?![a-zA-Z])",
    "embedded_font_files": rb"/FontFile[23]?(?![a-zA-Z0-9])",
    "image_xobjects": rb"/Subtype\s*/Image(?![a-zA-Z])",
}
# Embedded-file payload ladder. A PDF is a container: /Names
# /EmbeddedFiles (or a FileAttachment annotation) carries whole
# files text extraction never reads. Presence alone is not
# suspicion -- PDF/A-3 hybrid invoices embed XML by design --
# so the verdict is extension x disguise x opener: an .exe is a
# payload carrier, invoice.pdf.exe is a disguised one, and a
# .SettingContent-ms is the bypass attackers chose precisely
# because Acrobat blocks .exe attachments but not that one
# (TA505, 2018). A macro document is the next rung (HP Wolf
# 2022: embedded Word doc fetched an exploit). Beside a
# /Launch or JavaScript opener the PDF is a self-contained
# dropper; alone, the attachment still needs a human click.
_PDF_EMBED_CENSUS = {
    "embedded_files_name_tree": rb"/EmbeddedFiles(?![a-zA-Z])",
    "embedded_file_streams": rb"/Type\s*/EmbeddedFile(?![a-zA-Z])",
    "filespecs": rb"/Type\s*/Filespec(?![a-zA-Z])",
    "file_attachment_annotations":
        rb"/Subtype\s*/FileAttachment(?![a-zA-Z])",
}
_EMBED_RANKS = [
    (5, "executable_or_script_payload",
     {"exe", "dll", "bat", "cmd", "com", "scr", "msi", "ps1",
      "vbs", "vbe", "js", "jse", "wsf", "wsh", "hta", "jar",
      "sh", "apk", "dmg", "pkg", "deb", "run", "cpl", "inf",
      "reg", "gadget", "msp", "pif", "application", "xbap"}),
    (5, "settings_or_shortcut_bypass",
     {"settingcontent-ms", "lnk", "url", "scf", "diagcab",
      "msc", "msh", "msh1", "msh2", "library-ms", "search-ms"}),
    (4, "macro_enabled_document",
     {"docm", "dotm", "xlsm", "xltm", "xlam", "pptm", "potm",
      "ppam", "ppsm", "sldm"}),
    (3, "office_document_carrier",
     {"doc", "docx", "dot", "xls", "xlsx", "xlt", "ppt", "pptx",
      "rtf", "odt", "ods", "odp", "xps"}),
    (3, "nested_archive_uninspected",
     {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso",
      "img", "cab", "ace", "arj"}),
    (2, "nested_pdf_uninspected", {"pdf"}),
    (1, "data_attachment",
     {"xml", "txt", "csv", "json", "png", "jpg", "jpeg", "gif",
      "svg", "mp3", "mp4", "wav", "ics", "vcf", "md"}),
]
_BENIGN_INNER = {"pdf", "doc", "docx", "xls", "xlsx", "txt",
                 "jpg", "jpeg", "png", "xml", "zip"}


def _pdf_literal(raw):
    """Unescape a PDF literal-string body (bytes -> str)."""
    out, i = bytearray(), 0
    while i < len(raw):
        c = raw[i:i + 1]
        if c == b"\\" and i + 1 < len(raw):
            nxt = raw[i + 1:i + 2]
            if nxt in b"nrtbf":
                out += {b"n": b"\n", b"r": b"\r", b"t": b"\t",
                        b"b": b"\b", b"f": b"\f"}[nxt]
                i += 2
            elif nxt.isdigit():
                j = i + 1
                while j < min(i + 4, len(raw)) and raw[j:j + 1].isdigit():
                    j += 1
                out.append(int(raw[i + 1:j], 8) & 0xFF)
                i = j
            elif nxt in (b"\r", b"\n"):   # line continuation
                i += 2
                if nxt == b"\r" and raw[i:i + 1] == b"\n":
                    i += 1
            else:
                out += nxt
                i += 2
        else:
            out += c
            i += 1
    if out[:2] in (b"\xfe\xff", b"\xff\xfe"):
        return bytes(out).decode("utf-16", "replace")
    return bytes(out).decode("latin-1", "replace")


def _attachment_verdict(name):
    clean = name.strip().rstrip(". ")
    parts = clean.rsplit(".", 2)
    ext = parts[-1].lower() if len(parts) > 1 else ""
    rank, verdict = 2, "unknown_type_uninspected"
    for r, v, exts in _EMBED_RANKS:
        if ext in exts:
            rank, verdict = r, v
            break
    disguises = []
    if (len(parts) == 3 and parts[1].lower() in _BENIGN_INNER
            and rank >= 4):
        disguises.append("double_extension_disguise")
    if any(ch in name for ch in "\u202a\u202b\u202c\u202d\u202e"
                                 "\u2066\u2067\u2068\u2069"):
        disguises.append("bidi_control_disguise")
        rank = max(rank, 4)
    if clean != name.strip():
        disguises.append("trailing_dot_or_space")
    return {"name": name[:200], "extension": ext or None,
            "rank": rank, "verdict": verdict,
            "disguises": disguises}


def _pdf_facts(path, facts):
    facts["format"] = "pdf"
    counts, page_objs, eofs = [], 0, 0
    census = dict.fromkeys(_PDF_CENSUS, 0)
    embed = dict.fromkeys(_PDF_EMBED_CENSUS, 0)
    actions = dict.fromkeys(_PDF_ACTIONS, 0)
    active, plain_active, uri_targets = set(), set(), set()
    attach_names, af_relationships = set(), set()
    encrypt, objstm, acroform, sig = False, False, False, False
    tail = b""
    with open(path, "rb") as f:
        head = f.read(1024)
        m = re.search(rb"%PDF-(\d+\.\d+)", head)
        facts["pdf_version"] = m.group(1).decode() if m else None
        facts["header_offset"] = m.start() if m else None
        facts["linearized"] = b"/Linearized" in head
        f.seek(0)
        while True:                     # streamed raw-name scan
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            buf = tail + chunk
            eofs += buf.count(b"%%EOF")
            page_objs += len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", buf))
            for key, pat in _PDF_CENSUS.items():
                census[key] += len(re.findall(pat, buf))
            for m in re.finditer(rb"/Type\s*/Pages\b.{0,200}?/Count\s+(\d+)",
                                 buf, re.S):
                counts.append(int(m.group(1)))
            deob = _deobfuscate_pdf_names(buf)
            for name in _PDF_ACTIVE:
                pat = re.escape(name) + rb"(?![a-zA-Z])"
                if re.search(pat, buf):
                    plain_active.add(name.decode())
                if re.search(pat, deob):
                    active.add(name.decode())
            for kind in _PDF_ACTIONS:
                actions[kind] += len(re.findall(
                    rb"/S\s*/" + kind.encode() + rb"(?![a-zA-Z])", deob))
            for m in re.finditer(rb"/URI\s*\(([^)]{1,2048})\)", deob):
                if len(uri_targets) < 64:
                    uri_targets.add(m.group(1)[:2048])
            for key, pat in _PDF_EMBED_CENSUS.items():
                embed[key] += len(re.findall(pat, deob))
            # candidate attachment names: /F and /UF string values.
            # Only emitted when an embedded-file marker exists --
            # /F also names Launch/SubmitForm targets, which are
            # not attachments and must not be labelled as such.
            for m in re.finditer(
                    rb"/(?:UF|F)\s*\(((?:\\.|[^()\\]){1,512})\)", deob):
                if len(attach_names) < 64:
                    attach_names.add(_pdf_literal(m.group(1)))
            for m in re.finditer(
                    rb"/(?:UF|F)\s*<([0-9A-Fa-f\s]{4,1024})>", deob):
                if len(attach_names) < 64:
                    try:
                        attach_names.add(_pdf_literal(bytes.fromhex(
                            re.sub(rb"\s", b"", m.group(1)).decode())))
                    except ValueError:
                        pass
            for m in re.finditer(rb"/AFRelationship\s*/(\w+)", deob):
                af_relationships.add(m.group(1).decode())
            encrypt = encrypt or bool(re.search(rb"/Encrypt(?![a-zA-Z])", buf))
            objstm = objstm or b"/ObjStm" in buf
            acroform = acroform or b"/AcroForm" in buf
            sig = sig or bool(re.search(rb"/Type\s*/Sig(?![a-zA-Z])", buf))
            tail = buf[-4096:]          # overlap: names split across reads
            # the overlap is rescanned next round: subtract its counts
            # now, add the final tail back after the loop
            eofs -= tail.count(b"%%EOF")
            page_objs -= len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", tail))
            for key, pat in _PDF_CENSUS.items():
                census[key] -= len(re.findall(pat, tail))
            deob_tail = _deobfuscate_pdf_names(tail)
            for kind in _PDF_ACTIONS:
                actions[kind] -= len(re.findall(
                    rb"/S\s*/" + kind.encode() + rb"(?![a-zA-Z])",
                    deob_tail))
            for key, pat in _PDF_EMBED_CENSUS.items():
                embed[key] -= len(re.findall(pat, deob_tail))
    eofs += tail.count(b"%%EOF")
    page_objs += len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", tail))
    for key, pat in _PDF_CENSUS.items():
        census[key] += len(re.findall(pat, tail))
    deob_tail = _deobfuscate_pdf_names(tail)
    for kind in _PDF_ACTIONS:
        actions[kind] += len(re.findall(
            rb"/S\s*/" + kind.encode() + rb"(?![a-zA-Z])", deob_tail))
    for key, pat in _PDF_EMBED_CENSUS.items():
        embed[key] += len(re.findall(pat, deob_tail))
    has_embedded = any(embed.values())
    attachments = (sorted((_attachment_verdict(n)
                           for n in attach_names if n.strip()),
                          key=lambda a: (-a["rank"], a["name"]))
                   if has_embedded else [])
    facts.update({
        "revisions": eofs,              # incremental updates append %%EOF
        "encrypted": encrypt,
        "object_streams": objstm,
        "acroform": acroform, "signed": sig,
        "active_content": sorted(active),
        # absence != proof: object streams can still hide names
        "active_content_scan": "raw_names_plus_hex_deobfuscated",
        "obfuscated_active_names": sorted(active - plain_active),
        "pdf_actions": {k: v for k, v in actions.items() if v},
        "pdf_action_triggers": {
            "open_action": "/OpenAction" in active,
            "additional_actions": "/AA" in active},
        "uri_targets": [_redact_target(t.decode("latin-1"))
                        for t in sorted(uri_targets)[:20]],
        "uri_target_count": len(uri_targets),
        "embedded_files": embed,
        "attachments": attachments[:20],
        "attachment_count": len(attachments),
        "af_relationships": sorted(af_relationships),
        **census,
        "census_basis": ("raw_names_object_streams_may_hide_counts"
                         if objstm else "raw_names"),
    })
    # Two-signal scanned verdict: neither signal alone decides.
    # Images + <2 fonts = pure scan (one font is usually the
    # scanner's own stamp/header, not document text). Images +
    # fonts = born-digital with figures OR a searchable scan with
    # an invisible OCR layer -- text first, OCR only if extraction
    # comes back near-empty. No images + no fonts = blank/vector:
    # OCR would be wasted. Object streams can hide both counts,
    # so under /ObjStm the verdict is named possible, not likely.
    fonts, images = census["font_objects"], census["image_xobjects"]
    if images and fonts < 2:
        route = ("scanned_possible_ocr_route_object_streams_hide_census"
                 if objstm else "scanned_likely_ocr_route")
        facts["issues"].append("pdf_scanned_likely_no_text_layer_ocr_route"
                               if not objstm else
                               "pdf_scanned_possible_census_hidden_by_"
                               "object_streams")
    elif images and fonts >= 2:
        route = "mixed_or_searchable_scan_text_first_ocr_if_empty"
    elif fonts >= 2:
        route = "text_route"
    elif objstm:
        route = "unknown_object_streams_hide_census"
    else:
        route = "no_text_no_image_blank_or_vector_ocr_wasted"
    facts["extraction_route"] = route
    if counts:
        facts["page_count"] = max(counts)
        facts["page_count_basis"] = "pages_tree_count"
    elif page_objs:
        facts["page_count"] = page_objs
        facts["page_count_basis"] = "visible_page_objects"
    else:
        facts["page_count"] = None
        facts["page_count_basis"] = ("unknown_object_streams" if objstm
                                     else "unknown")
    if eofs == 0:
        facts["truncated"] = True
        facts["issues"].append("pdf_no_eof_truncated")
    if encrypt:
        facts["issues"].append("pdf_encrypted_password_or_rights")
    # Action ladder: type x trigger. An automatic trigger
    # (/OpenAction, /AA) beside a dangerous type is named
    # fires-without-click -- raw names cannot prove WHICH action
    # the trigger points at, so the basis says co-occurrence,
    # never a fabricated wiring diagram.
    auto = "/OpenAction" in active or "/AA" in active
    # script also hides in the /Names tree and /JS key, no /S
    js_present = bool(actions.get("JavaScript")
                      or {"/JavaScript", "/JS"} & active)
    dangerous = [k for k in ("SubmitForm", "GoToR", "GoToE",
                             "ImportData", "URI") if actions.get(k)]
    if js_present:
        dangerous.append("JavaScript")
    if actions.get("Launch"):
        risk, rank = "launch_action_runs_program", 5
    elif auto and any(k in dangerous for k in
                      ("JavaScript", "SubmitForm", "ImportData")):
        risk, rank = "script_or_form_action_fires_without_click", 5
    elif auto and dangerous:
        risk, rank = "remote_or_uri_action_fires_without_click", 4
    elif any(k in dangerous for k in ("SubmitForm", "ImportData",
                                      "GoToR", "GoToE")):
        risk, rank = "form_or_remote_action_on_interaction", 3
    elif js_present:
        risk, rank = "javascript_action_on_interaction", 3
    elif actions.get("URI"):
        risk, rank = "uri_hyperlink_click_only", 1
    else:
        risk, rank = None, 0
    facts["pdf_action_risk"] = risk
    facts["pdf_action_rank"] = rank
    facts["pdf_fires_without_click"] = rank >= 4
    facts["pdf_action_basis"] = ("action_type_census_x_trigger_"
                                 "cooccurrence_raw_names")
    if active:
        facts["issues"].append("pdf_active_content_do_not_open_in_viewer")
    if actions.get("Launch"):
        facts["issues"].append("pdf_launch_action_do_not_open")
    if rank >= 4:
        facts["issues"].append("pdf_action_fires_without_click_suspect")
    if active - plain_active:
        facts["issues"].append("pdf_obfuscated_active_names_evasion")
    if facts["page_count"] is None:
        facts["issues"].append("pdf_page_count_unknown")
    # Embedded payload x opener: extraction ignores attachments
    # (parse_ready unchanged, named), but a payload beside a
    # Launch/JavaScript opener is a self-contained dropper --
    # the script asks the reader to open the file it carried in.
    top = attachments[0]["rank"] if attachments else 0
    opener = bool(actions.get("Launch") or js_present)
    if has_embedded and top >= 4 and opener:
        embed_risk, embed_rank = "embedded_payload_with_opener_dropper", 5
    elif has_embedded and top >= 4:
        embed_risk, embed_rank = "embedded_payload_carrier", top
    elif has_embedded and top == 3:
        embed_risk, embed_rank = "embedded_document_or_archive_carrier", 3
    elif has_embedded:
        embed_risk = "embedded_files_uninspected_by_extraction"
        embed_rank = max(top, 1)
    else:
        embed_risk, embed_rank = None, 0
    facts["pdf_embedded_risk"] = embed_risk
    facts["pdf_embedded_rank"] = embed_rank
    facts["pdf_embedded_basis"] = ("filespec_name_census_x_extension_"
                                   "x_opener_cooccurrence_raw_names")
    if has_embedded:
        facts["issues"].append(
            "pdf_embedded_files_uninspected_by_text_extraction")
    if embed_rank >= 5:
        facts["issues"].append(
            "pdf_embedded_payload_do_not_open_attachment")
    elif embed_rank >= 3:
        facts["issues"].append("pdf_embedded_carrier_inspect_before_open")
    if any(a["disguises"] for a in attachments):
        facts["issues"].append("pdf_attachment_name_disguise_suspect")
    facts["parse_ready"] = not encrypt and eofs > 0


def _core_props(zf, names, facts):
    if "docProps/core.xml" not in names:
        return
    info = zf.getinfo("docProps/core.xml")
    if info.file_size > _CORE_CAP:
        facts["issues"].append("core_props_oversized_not_read")
        return
    raw = zf.read("docProps/core.xml")  # capped above, ratio checked by caller
    if b"<!DOCTYPE" in raw:             # entity expansion lives here
        facts["issues"].append("core_props_doctype_refused")
        return
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        facts["issues"].append("core_props_unparseable")
        return
    props = {}
    for el in root:
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("title", "creator", "created", "modified",
                   "lastModifiedBy") and el.text:
            props[tag] = el.text.strip()[:200]
    if props:
        facts["core_properties"] = props


# Fetch-on-open ladder for external relationships. A macro-free
# OOXML file can still phone home: Word fetches an attachedTemplate
# (which can carry macros) on open, an external image is a tracking
# pixel on render, an external workbook/OLE link pulls data, a UNC
# target can leak an NTLM hash to an SMB server. A hyperlink only
# fires on click. Ranking by what happens WITHOUT a click separates
# "links out" from "fetches on open" -- the distinction a scanner
# that only hunts macros misses. Targets are redacted to
# scheme+host+path-extension: the host is the triage fact, while
# userinfo/query/fragment (tracking tokens, credentials, local
# usernames in paths) are named present, never echoed.
_REL_CAP = 256 * 1024           # per .rels part, bytes uncompressed
_REL_PARTS_MAX = 64
_REL_TOTAL_CAP = 1024 * 1024
_REL_KIND = {                   # Type suffix -> (kind, rank)
    "attachedtemplate": ("remote_template_fetch_on_open", 5),
    "oleobject": ("external_ole_object", 4),
    "package": ("external_embedded_package", 4),
    "externallink": ("external_workbook_link", 4),
    "image": ("external_image_tracking_on_render", 3),
    "hyperlink": ("hyperlink_click_only", 1),
}


def _redact_target(target):
    t = target.strip()
    unc = t.startswith(("\\\\", "//")) and "://" not in t[:8]
    scheme = None
    m = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", t)
    if m and not re.match(r"^[a-zA-Z]:[\\/]", t):   # not a drive path
        scheme = m.group(1).lower()
    host = query = userinfo = fragment = False
    path = t
    if scheme:
        try:
            parts = urlsplit(t)
            host = parts.hostname
            query, fragment = bool(parts.query), bool(parts.fragment)
            userinfo = "@" in parts.netloc
            path = parts.path
        except ValueError:
            host = None
    elif unc:
        host = t.strip("\\/").split("\\")[0].split("/")[0].lower() or None
        scheme = "unc_smb"
    ext = os.path.splitext(path.split("?")[0])[1].lower()[:12] or None
    return {"scheme": scheme, "host": host, "path_extension": ext,
            "query_present": query, "userinfo_present": userinfo,
            "fragment_present": fragment, "unc_smb": bool(unc or
            scheme in ("smb", "cifs"))}


def _external_rels(zf, infos, facts):
    rel_parts = [i for i in infos
                 if i.filename == "_rels/.rels" or
                 "/_rels/" in i.filename and
                 i.filename.endswith(".rels")]
    ext_link_parts = sorted(i.filename for i in infos
                            if "/externallinks/" in
                            i.filename.lower() and
                            i.filename.lower().endswith(".xml"))
    found, scanned, skipped, budget = [], 0, 0, _REL_TOTAL_CAP
    for info in rel_parts[:_REL_PARTS_MAX]:
        if info.file_size > _REL_CAP or info.file_size > budget:
            skipped += 1
            continue
        budget -= info.file_size
        with zf.open(info) as fh:
            raw = fh.read(_REL_CAP + 1)
        if b"<!DOCTYPE" in raw:
            skipped += 1
            continue
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            skipped += 1
            continue
        scanned += 1
        for el in root.iter():
            if el.tag.rsplit("}", 1)[-1] != "Relationship":
                continue
            if (el.get("TargetMode") or "").lower() != "external":
                continue
            rtype = (el.get("Type") or "").rsplit("/", 1)[-1].lower()
            kind, rank = _REL_KIND.get(
                rtype, ("external_relationship_other", 2))
            red = _redact_target(el.get("Target") or "")
            if red["unc_smb"]:
                kind, rank = "unc_smb_credential_leak_suspect", max(rank, 5)
            found.append({"part": info.filename, "type": rtype or None,
                          "kind": kind, "rank": rank, **red})
    # Excel externalLink parts: DDE/OLE descriptors live inside,
    # named by raw tag census under the same caps (never resolved).
    dde = ole = 0
    for name in ext_link_parts[:16]:
        info = zf.getinfo(name)
        if info.file_size > _REL_CAP:
            continue
        with zf.open(info) as fh:
            raw = fh.read(_REL_CAP + 1)
        dde += len(re.findall(rb"<[^>]*:?ddeLink[\s/>]", raw))
        ole += len(re.findall(rb"<[^>]*:?oleLink[\s/>]", raw))
    found.sort(key=lambda r: -r["rank"])
    top = found[0] if found else None
    facts.update({
        "external_relationships": found[:20],
        "external_relationship_count": len(found),
        "rels_parts_scanned": scanned,
        "rels_parts_skipped_capped_or_unparseable": skipped,
        "external_link_parts": ext_link_parts,
        "dde_link_descriptors": dde, "ole_link_descriptors": ole,
        "fetch_on_open_risk": top["kind"] if top and top["rank"] >= 3
        else None,
        "phone_home_on_open": bool(top and top["rank"] >= 3),
        "external_scan_basis": ("rels_parts_capped_doctype_refused_"
                                "targets_redacted_never_fetched"),
    })
    kinds = {r["kind"] for r in found}
    if "remote_template_fetch_on_open" in kinds:
        facts["issues"].append(
            "remote_template_relationship_do_not_open_in_office")
    if "unc_smb_credential_leak_suspect" in kinds:
        facts["issues"].append("unc_smb_external_target_credential_leak")
    if kinds & {"external_ole_object", "external_embedded_package",
                "external_workbook_link"} or dde or ole:
        facts["issues"].append("external_data_link_do_not_update_on_open")
    if "external_image_tracking_on_render" in kinds:
        facts["issues"].append("external_image_tracking_pixel_suspect")
    if skipped:
        facts["issues"].append("some_rels_parts_not_scanned_capped")


# OOXML embedded-object ladder, PDF embedded-file mirror. A
# macro-free DOCX can still carry a second document: word/
# embeddings/oleObject1.bin is an OLE Package (any file, program
# included, behind a sender-chosen icon; double-click unpacks and
# opens it), activeX parts are controls, and w:altChunk imports
# another part into the body ON OPEN -- the wrapper imports an
# RTF, Word's RTF parser then processes its OLE objects, so the
# visible document is not the document that runs. Presence alone
# is not suspicion (an embedded .xlsx is normal chart data), so
# the verdict is part x magic x import-trigger x size-share:
# altChunk fires without a click, a Package waits for one, and
# an embedded part claiming most of the package bytes means the
# wrapper is the carrier, not the content (28 MiB RTF imported
# by a 5.7 MB invoice DOCX). Declared content types can lie too:
# a Default mapping .xml -> application/rtf makes a part RTF to
# Word whatever its name says. Only headers are sniffed (512 B);
# nothing is extracted, resolved, or executed.
def _sniff_magic(head):
    if head[:2] == b"MZ":
        return "pe_executable"
    if head[:4] == b"\x7fELF":
        return "elf_executable"
    if head[:8] == _OLE2:
        return "ole2_compound"
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "zip_container"
    if head.startswith(b"{\\rtf"):
        return "rtf"
    if b"%PDF-" in head[:1024]:
        return "pdf"
    if head[:2] == b"#!":
        return "script_shebang"
    low = head[:512].lower()
    if b"<html" in low or b"<!doctype html" in low:
        return "html"
    return None


def _embedded_objects(zf, infos, facts):
    by_name = {i.filename: i for i in infos}
    total = facts.get("uncompressed_bytes_claimed") or 0
    # declared content types: Defaults by extension, Overrides
    # by part name -- the type Word believes, name aside.
    defaults, overrides, lies = {}, {}, []
    if "[Content_Types].xml" in by_name:
        info = by_name["[Content_Types].xml"]
        if info.file_size <= _REL_CAP:
            with zf.open(info) as fh:
                raw = fh.read(_REL_CAP + 1)
            if b"<!DOCTYPE" not in raw:
                try:
                    root = ET.fromstring(raw)
                except ET.ParseError:
                    root = None
                if root is not None:
                    for el in root.iter():
                        tag = el.tag.rsplit("}", 1)[-1]
                        if tag == "Default":
                            defaults[(el.get("Extension") or "")
                                     .lower()] = \
                                (el.get("ContentType") or "").lower()
                        elif tag == "Override":
                            overrides[(el.get("PartName") or "")
                                      .lstrip("/")] = \
                                (el.get("ContentType") or "").lower()
    for ext, ctype in sorted(defaults.items()):
        if ext in ("xml", "txt") and any(
                k in ctype for k in ("rtf", "html", "mhtml")):
            lies.append({"extension": ext, "declared": ctype})
    # altChunk relationships (aFChunk type): internal import on
    # open; an external one is already the fetch-on-open ladder.
    altchunk = []
    for info in infos:
        name = info.filename
        if not (name == "_rels/.rels" or
                ("/_rels/" in name and name.endswith(".rels"))):
            continue
        if info.file_size > _REL_CAP:
            continue
        with zf.open(info) as fh:
            raw = fh.read(_REL_CAP + 1)
        if b"<!DOCTYPE" in raw:
            continue
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            continue
        base = name.split("/_rels/")[0] + "/" if "/_rels/" in name \
            else ""
        for el in root.iter():
            if el.tag.rsplit("}", 1)[-1] != "Relationship":
                continue
            rtype = (el.get("Type") or "").rsplit("/", 1)[-1].lower()
            if rtype != "afchunk":
                continue
            if (el.get("TargetMode") or "").lower() == "external":
                continue
            target = (el.get("Target") or "").lstrip("/")
            if not target.startswith(base) and "/" not in target:
                target = base + target
            altchunk.append(target)
    objects, seen = [], set()

    def add(part, trigger):
        if part in seen:
            return
        seen.add(part)
        info = by_name.get(part)
        ext = os.path.splitext(part)[1].lower().lstrip(".")
        declared = overrides.get(part) or defaults.get(ext)
        magic = None
        if info is not None and not (info.flag_bits & 1):
            with zf.open(info) as fh:
                magic = _sniff_magic(fh.read(512))
        base_v = _attachment_verdict(part.rsplit("/", 1)[-1])
        if trigger == "altchunk_import_on_open":
            if info is None:
                rank, verdict = 3, "broken_altchunk_import_chain"
            elif magic in ("pe_executable", "elf_executable",
                           "script_shebang"):
                rank, verdict = 5, "altchunk_imports_program"
            elif magic == "rtf" or ext == "rtf" or \
                    (declared and "rtf" in declared):
                rank, verdict = 4, "altchunk_imports_rtf_on_open"
            elif magic == "html" or ext in ("html", "htm", "mht",
                                            "mhtml"):
                rank, verdict = 3, "altchunk_imports_html_on_open"
            else:
                rank, verdict = 2, "altchunk_import_on_open"
        elif "/activex/" in part.lower():
            rank, verdict = 4, "activex_control_part"
        elif magic in ("pe_executable", "elf_executable",
                       "script_shebang"):
            rank, verdict = 5, "packaged_program_magic"
        elif magic == "ole2_compound":
            rank, verdict = 4, "ole_package_uninspected"
        elif ext in ("xlsx", "xls") and trigger == "embedded_part":
            rank, verdict = 2, "embedded_workbook_data"
        else:
            rank, verdict = base_v["rank"], base_v["verdict"]
        objects.append({
            "part": part, "trigger": trigger, "rank": rank,
            "verdict": verdict, "magic": magic,
            "declared_content_type": declared,
            "claimed_bytes": info.file_size if info else None,
            "present": info is not None,
            "disguises": base_v["disguises"]})

    for target in altchunk:
        add(target, "altchunk_import_on_open")
    for info in infos:
        low = info.filename.lower()
        base_name = low.rsplit("/", 1)[-1]
        if "/embeddings/" in low or "/activex/" in low or \
                base_name.startswith("oleobject"):
            add(info.filename, "embedded_part")
    objects.sort(key=lambda o: (-o["rank"], o["part"]))
    claimed = sum(o["claimed_bytes"] or 0 for o in objects)
    share = round(claimed / total, 3) if total else None
    dominant = bool(share is not None and share >= 0.5
                    and claimed >= 1024 * 1024)
    top = objects[0]["rank"] if objects else 0
    if dominant:
        top = max(top, 3)
    if top >= 5:
        risk = "embedded_program_or_import_dropper"
    elif top == 4:
        risk = "embedded_object_or_rtf_import_inspect"
    elif top == 3:
        risk = "embedded_carrier_or_broken_import"
    elif objects:
        risk = "embedded_parts_uninspected_by_extraction"
    else:
        risk = None
    facts.update({
        "embedded_objects": objects[:20],
        "embedded_object_count": len(objects),
        "altchunk_import_count": len(altchunk),
        "embedded_claimed_bytes": claimed,
        "embedded_byte_share": share,
        "wrapper_mostly_embedded_payload": dominant,
        "content_type_lies": lies,
        "ooxml_embedded_risk": risk,
        "ooxml_embedded_rank": top,
        "ooxml_embedded_basis": ("part_census_x_magic_header_x_"
                                 "import_trigger_x_size_share_"
                                 "nothing_extracted"),
    })
    if altchunk:
        facts["issues"].append(
            "altchunk_import_on_open_visible_doc_not_whole_doc")
    if any(o["verdict"] == "broken_altchunk_import_chain"
           for o in objects):
        facts["issues"].append("altchunk_target_missing_broken_chain")
    if any(o["rank"] >= 5 for o in objects):
        facts["issues"].append(
            "embedded_program_magic_do_not_open_in_office")
    elif any(o["rank"] >= 4 for o in objects):
        facts["issues"].append(
            "embedded_ole_or_activex_inspect_before_open")
    if dominant:
        facts["issues"].append(
            "wrapper_document_mostly_embedded_payload")
    if lies:
        facts["issues"].append("declared_content_type_lie_suspect")


def _zip_facts(path, facts):
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        facts["format"] = "zip"
        facts["truncated"] = True
        facts["issues"].append("zip_central_directory_unreadable")
        return
    with zf:
        infos = zf.infolist()           # index only; nothing extracted
        names = [i.filename for i in infos]
        total = sum(i.file_size for i in infos)
        packed = sum(i.compress_size for i in infos)
        ratio = round(total / packed, 1) if packed else None
        worst = max(infos, key=lambda i: i.file_size / max(i.compress_size, 1),
                    default=None)
        kind = "zip"
        if "word/document.xml" in names:
            kind = "docx"
        elif "xl/workbook.xml" in names:
            kind = "xlsx"
        elif "ppt/presentation.xml" in names:
            kind = "pptx"
        elif "META-INF/container.xml" in names and "mimetype" in names:
            kind = "epub"
        elif "mimetype" in names:
            kind = "odf"
        elif "[Content_Types].xml" in names:
            kind = "ooxml_unknown"
        macros = sorted(n for n in names
                        if n.rsplit("/", 1)[-1].lower().startswith("vbaproject"))
        traversal = sorted(n for n in names
                           if n.startswith(("/", "\\")) or
                           ".." in n.replace("\\", "/").split("/"))
        dupes = sorted({n for n in names if names.count(n) > 1})
        nested = sorted(n for n in names if n.lower().endswith(
            (".zip", ".docx", ".xlsx", ".pptx", ".jar", ".apk")))
        bomb = bool(ratio and ratio > _BOMB_RATIO and total > _BOMB_BYTES)
        facts.update({
            "format": kind, "entries": len(infos),
            "uncompressed_bytes_claimed": total,
            "compressed_bytes": packed, "compression_ratio": ratio,
            "worst_entry": ({"name": worst.filename,
                             "ratio": round(worst.file_size /
                                            max(worst.compress_size, 1), 1)}
                            if worst else None),
            "macro_parts": macros, "traversal_entries": traversal,
            "duplicate_entries": dupes, "nested_archives": nested,
            "encrypted_entries": sum(1 for i in infos if i.flag_bits & 1),
            "zip_bomb_suspect": bomb,
            "sizes_basis": "central_directory_claims_not_extracted",
        })
        if bomb:
            facts["issues"].append("zip_bomb_shape_do_not_extract")
        if macros:
            facts["issues"].append("macro_project_present_do_not_open_in_office")
        if traversal:
            facts["issues"].append("path_traversal_entry_names")
        if dupes:
            facts["issues"].append("duplicate_entry_names_ambiguous")
        if facts["encrypted_entries"]:
            facts["issues"].append("encrypted_entries_present")
        if not bomb:                    # never inflate inside a bomb shape
            _core_props(zf, names, facts)
            _external_rels(zf, infos, facts)
            _embedded_objects(zf, infos, facts)
        facts["parse_ready"] = not bomb and not facts["encrypted_entries"]


def _text_facts(path, head, facts):
    if head.startswith(codecs.BOM_UTF32_LE) or \
            head.startswith(codecs.BOM_UTF32_BE):
        enc = "utf-32"
    elif head.startswith(codecs.BOM_UTF8):
        enc = "utf-8-sig"
    elif head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        enc = "utf-16"
    else:
        enc = "utf-8"
    dec = codecs.getincrementaldecoder(enc)(errors="strict")
    lines, chars, longest, cur, ok = 0, 0, 0, 0, True
    with open(path, "rb") as f:
        while True:
            chunk = f.read(256 * 1024)
            try:
                text = dec.decode(chunk, final=not chunk)
            except UnicodeDecodeError:
                ok = False
                break
            chars += len(text)
            for ch in text:
                if ch == "\n":
                    lines += 1
                    longest, cur = max(longest, cur), 0
                else:
                    cur += 1
            if not chunk:
                break
    if not ok:
        facts["format"] = None
        facts["issues"].append("unknown_format_not_text")
        return
    facts.update({"format": "text", "encoding": enc, "characters": chars,
                  "lines": lines + (1 if cur else 0),
                  "longest_line_chars": max(longest, cur),
                  "parse_ready": True})


def document_facts(path):
    """Everything the document container honestly proves, pre-parse.

    Returns format (from magic/container, never the extension),
    extension_mismatch when the name lies, a parse_ready verdict for
    handing the file to a text extractor, and named issues. PDF:
    version, revisions, encryption, page count with its basis, raw
    active-content names. ZIP/OOXML/EPUB/ODF: central-directory
    claims, ratio/bomb shape, macro/traversal/duplicate/encrypted
    entries, capped core properties. OLE2/RTF named, not inspected.
    Text: encoding/lines. Unknown files say so; missing raises.
    """
    size = os.path.getsize(path)        # missing raises
    ext = os.path.splitext(str(path))[1].lower()
    facts = {"path": str(path), "bytes": size, "format": None,
             "extension": ext or None, "extension_mismatch": False,
             "truncated": False, "parse_ready": False, "issues": []}
    with open(path, "rb") as f:
        head = f.read(1024)
    if b"%PDF-" in head:
        _pdf_facts(path, facts)
    elif head[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        _zip_facts(path, facts)
    elif head[:8] == _OLE2:
        facts["format"] = "ole2"
        facts["issues"].append("legacy_ole2_macros_possible_not_inspected")
        facts["parse_ready"] = True     # extractor reads streams, runs none
    elif head.startswith(b"{\\rtf"):
        facts["format"] = "rtf"
        facts["parse_ready"] = True
    elif size == 0:
        facts["issues"].append("empty_file")
    else:
        _text_facts(path, head, facts)
    claimed = _EXT_KIND.get(ext)
    if claimed and facts["format"] and claimed != facts["format"]:
        # docm/xlsm/pptm map to their base kind above; a macro part
        # under a macro-free extension is its own named mismatch
        facts["extension_mismatch"] = True
        facts["issues"].append(
            f"extension_claims_{claimed}_container_is_{facts['format']}")
    if facts.get("macro_parts") and ext in (".docx", ".xlsx", ".pptx"):
        facts["extension_mismatch"] = True
        facts["issues"].append("macro_project_under_macro_free_extension")
    return facts
