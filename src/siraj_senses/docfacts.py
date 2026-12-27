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
               b"/Launch", b"/EmbeddedFile", b"/RichMedia"]


_PDF_CENSUS = {  # raw-name census: scanned-vs-text routing signals
    "font_objects": rb"/Type\s*/Font(?![a-zA-Z])",
    "embedded_font_files": rb"/FontFile[23]?(?![a-zA-Z0-9])",
    "image_xobjects": rb"/Subtype\s*/Image(?![a-zA-Z])",
}


def _pdf_facts(path, facts):
    facts["format"] = "pdf"
    counts, page_objs, eofs = [], 0, 0
    census = dict.fromkeys(_PDF_CENSUS, 0)
    active, encrypt, objstm, acroform, sig = set(), False, False, False, False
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
            for name in _PDF_ACTIVE:
                if re.search(re.escape(name) + rb"(?![a-zA-Z])", buf):
                    active.add(name.decode())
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
    eofs += tail.count(b"%%EOF")
    page_objs += len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", tail))
    for key, pat in _PDF_CENSUS.items():
        census[key] += len(re.findall(pat, tail))
    facts.update({
        "revisions": eofs,              # incremental updates append %%EOF
        "encrypted": encrypt,
        "object_streams": objstm,
        "acroform": acroform, "signed": sig,
        "active_content": sorted(active),
        "active_content_scan": "raw_names_only",  # absence != proof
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
    if active:
        facts["issues"].append("pdf_active_content_do_not_open_in_viewer")
    if facts["page_count"] is None:
        facts["issues"].append("pdf_page_count_unknown")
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
