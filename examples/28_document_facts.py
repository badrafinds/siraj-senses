"""Zero-model documents: container facts before any parser runs.

Extensions lie; containers do not. A macro workbook renamed .xlsx,
an encrypted PDF, a zip-bomb DOCX -- all decided by magic bytes and
the container index before MarkItDown touches content.
document_facts reads only that index (nothing extracted) and names
a parse_ready verdict. Absence of flags is not proof of safety.
Zero dependencies:  python3 examples/28_document_facts.py
"""
import pathlib
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import dispatch, document_facts


def make_zip(parts, suffix):
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    with zipfile.ZipFile(f.name, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts:
            z.writestr(name, data)
    return f.name


docx = make_zip([("[Content_Types].xml", "<Types/>"),
                 ("word/document.xml", "<w:document/>")], ".docx")
print("honest docx parse_ready:", document_facts(docx)["parse_ready"])

sneaky = make_zip([("xl/workbook.xml", "<workbook/>"),
                   ("xl/vbaProject.bin", b"\xd0\xcf\x11\xe0")], ".xlsx")
facts = dispatch("senses_document_facts", {"document_path": sneaky})
print("macro workbook as .xlsx mismatch:", facts["extension_mismatch"],
      "| issues:", facts["issues"])

pdf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
pdf.write(b"%PDF-1.7\n2 0 obj << /Type /Pages /Count 12 >> endobj\n"
          b"trailer << /Encrypt 6 0 R >>\n%%EOF\n")
pdf.close()
facts = document_facts(pdf.name)
print("encrypted pdf pages:", facts["page_count"],
      "| parse_ready:", facts["parse_ready"], "| issues:", facts["issues"])
