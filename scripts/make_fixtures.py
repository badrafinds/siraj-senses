"""Regenerate the committed test fixtures (stdlib only, deterministic).

Fixtures are real files in real formats — a minimal valid DOCX (OOXML
zip), a minimal valid PDF with a text layer, an HTML invoice, and a WAV
with silence / tone / silence — so adapter integration tests exercise
the actual parsers, not mocks. Run: python3 scripts/make_fixtures.py
"""
import math
import pathlib
import struct
import wave
import zipfile

OUT = pathlib.Path(__file__).parents[1] / "tests" / "fixtures"

HTML = """<!DOCTYPE html>
<html><head><title>Invoice 26</title></head><body>
<h1>Invoice</h1>
<p>Total: 4,900 DZD</p>
<table><tr><th>Item</th><th>Price</th></tr>
<tr><td>GEO audit</td><td>4,900 DZD</td></tr></table>
</body></html>
"""

DOCX_PARTS = {
    "[Content_Types].xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
        'content-types"><Default Extension="rels" ContentType="application/'
        'vnd.openxmlformats-package.relationships+xml"/><Default '
        'Extension="xml" ContentType="application/xml"/><Override '
        'PartName="/word/document.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"),
    "_rels/.rels": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/'
        'package/2006/relationships"><Relationship Id="rId1" Type="http://'
        'schemas.openxmlformats.org/officeDocument/2006/relationships/'
        'officeDocument" Target="word/document.xml"/></Relationships>'),
    "word/document.xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/'
        'wordprocessingml/2006/main"><w:body>'
        "<w:p><w:pPr><w:pStyle w:val=\"Heading1\"/></w:pPr>"
        "<w:r><w:t>Invoice</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>Total: 4,900 DZD</w:t></w:r></w:p>"
        "</w:body></w:document>"),
}


def make_pdf(path):
    """Minimal one-page PDF with a real text layer (no library needed)."""
    stream = (b"BT /F1 24 Tf 72 720 Td (Invoice) Tj "
              b"0 -36 Td /F1 14 Tf (Total: 4,900 DZD) Tj ET")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, xref))
    path.write_bytes(bytes(out))


def make_wav(path, rate=16000):
    """1s silence, 1s 440Hz tone at 0.5 amplitude, 1s silence, mono 16-bit."""
    frames = bytearray()
    for i in range(rate * 3):
        t = i / rate
        sample = 0.5 * math.sin(2 * math.pi * 440 * t) if 1.0 <= t < 2.0 else 0.0
        frames += struct.pack("<h", int(sample * 32767))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "invoice.html").write_text(HTML, encoding="utf-8")
    with zipfile.ZipFile(OUT / "invoice.docx", "w",
                         zipfile.ZIP_DEFLATED) as z:
        for name, xml in DOCX_PARTS.items():
            z.writestr(name, xml)
    make_pdf(OUT / "invoice.pdf")
    make_wav(OUT / "tone.wav")
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
