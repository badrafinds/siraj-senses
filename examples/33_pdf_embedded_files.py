"""PDF embedded files: container inside the container.

Text extraction never reads attachments, so an embedded payload
is invisible unless the container facts name it. Presence alone
is not suspicion (PDF/A-3 invoices embed XML by design): the
ladder is extension x disguise x opener. A .SettingContent-ms
outranks a Word doc because Acrobat blocks .exe attachments but
not that bypass; invoice.pdf.exe is a disguise; a payload beside
JavaScript that opens it is a self-contained dropper.
Zero dependencies:  python3 examples/33_pdf_embedded_files.py
"""
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import document_facts

BASE = (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Count 1 >> endobj\n")


def spec(name):
    return (b"3 0 obj << /Type /Filespec /F (" + name + b") "
            b"/EF << /F 4 0 R >> >> endobj\n"
            b"4 0 obj << /Type /EmbeddedFile /Length 4 >> stream\n"
            b"data\nendstream endobj")


CASES = {
    "PDF/A-3 invoice XML": spec(b"invoice.xml"),
    "embedded Word doc": spec(b"REMMITANCE.docx"),
    "double-extension exe": spec(b"invoice.pdf.exe"),
    "settings bypass + JS opener": (
        spec(b"invoice.SettingContent-ms")
        + b"\n6 0 obj << /OpenAction << /S /JavaScript "
          b"/JS (this.exportDataObject()) >> >> endobj"),
}
for label, extra in CASES.items():
    fd, path = tempfile.mkstemp(suffix=".pdf")
    with os.fdopen(fd, "wb") as f:
        f.write(BASE + extra + b"\ntrailer << >>\n%%EOF\n")
    facts = document_facts(path)
    os.unlink(path)
    top = facts["attachments"][0]
    print(f"{label}: rank {facts['pdf_embedded_rank']} "
          f"{facts['pdf_embedded_risk']} "
          f"({top['name']}: {top['verdict']}"
          f"{', ' + ','.join(top['disguises']) if top['disguises'] else ''})")
