"""External relationships: a macro-free DOCX can still phone home.

Word fetches an attachedTemplate on open (it can carry the macros),
an external image is a tracking pixel on render, a UNC target can
leak an NTLM hash -- while a hyperlink only fires on click.
document_facts ranks external relationships by what happens without
a click, redacts targets to scheme+host+extension (query tokens and
credentials named present, never echoed), and never fetches.
Zero dependencies:  python3 examples/31_external_relationships.py
"""
import os
import pathlib
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import document_facts

REL = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.'
       'openxmlformats.org/package/2006/relationships">'
       '<Relationship Id="r1" Type="http://schemas.openxmlformats.org/'
       'officeDocument/2006/relationships/attachedTemplate" '
       'Target="https://templates.example.net/main.dotm?tok=secret" '
       'TargetMode="External"/>'
       '<Relationship Id="r2" Type="http://schemas.openxmlformats.org/'
       'officeDocument/2006/relationships/hyperlink" '
       'Target="https://example.org/report" TargetMode="External"/>'
       '</Relationships>')

fd, path = tempfile.mkstemp(suffix=".docx")
os.close(fd)
with zipfile.ZipFile(path, "w") as z:
    z.writestr("word/document.xml", "<w:document/>")
    z.writestr("word/_rels/settings.xml.rels", REL)

facts = document_facts(path)
print("macro_parts:", facts["macro_parts"], "| parse_ready:",
      facts["parse_ready"], "(text extraction never fetches)")
print("phone_home_on_open:", facts["phone_home_on_open"],
      "| top risk:", facts["fetch_on_open_risk"])
for r in facts["external_relationships"]:
    print(f" rank {r['rank']} {r['kind']}: {r['scheme']}://{r['host']}"
          f"{r['path_extension'] or ''} query_present={r['query_present']}")
print("issues:", facts["issues"])
assert "tok=secret" not in str(facts)
