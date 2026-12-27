"""OOXML embedded objects: the visible doc is not the whole doc.

A macro-free DOCX can carry a second document: an OLE Package
behind a sender-chosen icon (double-click unpacks any file,
program included), ActiveX controls, and w:altChunk, which
imports another part into the body ON OPEN -- the wrapper
imports an RTF and Word's RTF parser processes its objects.
Presence alone is not suspicion (embedded .xlsx is chart data):
the ladder is part x magic x import-trigger x size-share, and
declared content types can lie (.xml declared application/rtf).
Zero dependencies:  python3 examples/34_ooxml_embedded_objects.py
"""
import os
import pathlib
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import document_facts

CT = ('<Types xmlns="http://schemas.openxmlformats.org/package/'
      '2006/content-types"><Default Extension="xml" '
      'ContentType="application/xml"/></Types>')
DOC = '<w:document><w:body/></w:document>'
AF = ('<Relationships xmlns="http://schemas.openxmlformats.org/'
      'package/2006/relationships"><Relationship Id="rId9" '
      'Type="http://schemas.openxmlformats.org/officeDocument/'
      '2006/relationships/aFChunk" Target="etti.rtf"/>'
      '</Relationships>')

CASES = {
    "chart data workbook": (
        {"ppt/embeddings/sheet.xlsx": b"PK\x03\x04" + b"x" * 50}, False),
    "OLE package (icon click)": (
        {"word/embeddings/oleObject1.bin":
         bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 64}, False),
    "packaged program magic": (
        {"word/embeddings/oleObject1.bin": b"MZ" + b"\x90" * 64}, False),
    "altChunk imports RTF on open": (
        {"word/etti.rtf": b"{\\rtf1 {\\object\\objdata 00}}"}, True),
    "altChunk target missing": ({}, True),
}
for label, (parts, altchunk) in CASES.items():
    fd, path = tempfile.mkstemp(suffix=".docx")
    with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(fh, "w") as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("word/document.xml", DOC)
        if altchunk:
            z.writestr("word/_rels/document.xml.rels", AF)
        for name, data in parts.items():
            z.writestr(name, data)
    facts = document_facts(path)
    os.unlink(path)
    top = facts["embedded_objects"][0]
    print(f"{label}: rank {facts['ooxml_embedded_rank']} "
          f"{facts['ooxml_embedded_risk']} "
          f"({top['part']}: {top['verdict']}, "
          f"trigger={top['trigger']})")
