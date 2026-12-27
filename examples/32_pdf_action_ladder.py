"""PDF action ladder: the same /URI, two different documents.

On a link annotation /URI is a normal hyperlink (click only).
Under /OpenAction it is a no-click phish. /Launch runs a program,
/SubmitForm posts the form, and hex-escaped names (/J#61vaScript)
evade scanners that match raw names only. document_facts ranks
action type x trigger, deobfuscates names, redacts URI targets to
scheme+host+extension, and never opens anything in a viewer.
Zero dependencies:  python3 examples/32_pdf_action_ladder.py
"""
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import document_facts

BASE = (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Count 1 >> endobj\n")
CASES = {
    "hyperlink (click)": (b"3 0 obj << /Subtype /Link /A << /S /URI "
                          b"/URI (https://example.org/report) >> >> endobj"),
    "open-action phish": (b"3 0 obj << /OpenAction << /S /URI "
                          b"/URI (https://login.example.net/?tok=secret) "
                          b">> >> endobj"),
    "obfuscated script": (b"3 0 obj << /OpenAction << /S /J#61vaScript "
                          b"/J#53 (app.alert()) >> >> endobj"),
}
for label, extra in CASES.items():
    fd, path = tempfile.mkstemp(suffix=".pdf")
    with os.fdopen(fd, "wb") as f:
        f.write(BASE + extra + b"\ntrailer << >>\n%%EOF\n")
    facts = document_facts(path)
    os.unlink(path)
    print(f"{label}: rank {facts['pdf_action_rank']} "
          f"{facts['pdf_action_risk']} "
          f"fires_without_click={facts['pdf_fires_without_click']} "
          f"obfuscated={facts['obfuscated_active_names']}")
    assert "tok=secret" not in str(facts)
