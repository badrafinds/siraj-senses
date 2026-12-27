"""OOXML embedded-object ladder: part x magic x trigger x share."""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import document_facts

CT = ('<?xml version="1.0"?><Types xmlns="http://schemas.openxml.'
      'org/package/2006/content-types">'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Default Extension="rels" ContentType="application/vnd.'
      'openxmlformats-package.relationships+xml"/>'
      '<Override PartName="/word/document.xml" ContentType='
      '"application/vnd.openxmlformats-officedocument.'
      'wordprocessingml.document.main+xml"/>{extra}</Types>')
DOC = ('<w:document xmlns:w="http://schemas.openxmlformats.org/'
       'wordprocessingml/2006/main"><w:body>{body}</w:body>'
       '</w:document>')
RELS = ('<Relationships xmlns="http://schemas.openxmlformats.org/'
        'package/2006/relationships">{rels}</Relationships>')
AF = ('<Relationship Id="rId9" Type="http://schemas.openxmlformats'
      '.org/officeDocument/2006/relationships/aFChunk" '
      'Target="{target}"/>')


def _docx(parts, ct_extra="", body="", rels=""):
    fd, path = tempfile.mkstemp(suffix=".docx")
    with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(fh, "w") as z:
        z.writestr("[Content_Types].xml", CT.format(extra=ct_extra))
        z.writestr("word/document.xml", DOC.format(body=body))
        if rels:
            z.writestr("word/_rels/document.xml.rels",
                       RELS.format(rels=rels))
        for name, data in parts.items():
            z.writestr(name, data)
    return path


class OoxmlEmbedded(unittest.TestCase):
    def facts(self, *a, **kw):
        path = _docx(*a, **kw)
        self.addCleanup(os.unlink, path)
        return document_facts(path)

    def test_plain_docx_no_objects(self):
        f = self.facts({})
        self.assertEqual(f["embedded_object_count"], 0)
        self.assertEqual(f["ooxml_embedded_rank"], 0)
        self.assertIsNone(f["ooxml_embedded_risk"])

    def test_chart_workbook_data_low_rank(self):
        f = self.facts({"ppt/embeddings/Microsoft_Excel_Worksheet.xlsx":
                        b"PK\x03\x04" + b"x" * 100})
        self.assertEqual(f["embedded_objects"][0]["verdict"],
                         "embedded_workbook_data")
        self.assertEqual(f["ooxml_embedded_rank"], 2)

    def test_ole_package_uninspected(self):
        f = self.facts({"word/embeddings/oleObject1.bin":
                        bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 64})
        o = f["embedded_objects"][0]
        self.assertEqual(o["magic"], "ole2_compound")
        self.assertEqual(o["verdict"], "ole_package_uninspected")
        self.assertEqual(f["ooxml_embedded_rank"], 4)
        self.assertTrue(f["parse_ready"])  # extraction ignores it

    def test_packaged_program_magic_top_rank(self):
        f = self.facts({"word/embeddings/oleObject1.bin":
                        b"MZ" + b"\x90" * 64})
        self.assertEqual(f["embedded_objects"][0]["verdict"],
                         "packaged_program_magic")
        self.assertEqual(f["ooxml_embedded_rank"], 5)
        self.assertIn("embedded_program_magic_do_not_open_in_office",
                      f["issues"])

    def test_altchunk_rtf_import_on_open(self):
        f = self.facts(
            {"word/etti.rtf": b"{\\rtf1 {\\object\\objdata 00}}"},
            body='<w:altChunk r:id="rId9"/>',
            rels=AF.format(target="etti.rtf"))
        o = f["embedded_objects"][0]
        self.assertEqual(o["part"], "word/etti.rtf")
        self.assertEqual(o["verdict"], "altchunk_imports_rtf_on_open")
        self.assertEqual(f["altchunk_import_count"], 1)
        self.assertIn(
            "altchunk_import_on_open_visible_doc_not_whole_doc",
            f["issues"])

    def test_altchunk_missing_target_broken_chain(self):
        f = self.facts({}, rels=AF.format(target="relev.xml"))
        o = f["embedded_objects"][0]
        self.assertFalse(o["present"])
        self.assertEqual(o["verdict"], "broken_altchunk_import_chain")
        self.assertIn("altchunk_target_missing_broken_chain",
                      f["issues"])

    def test_content_type_lie_xml_declared_rtf(self):
        ct = CT.format(extra="").replace(
            'Extension="xml" ContentType="application/xml"',
            'Extension="xml" ContentType="application/rtf"')
        fd, path = tempfile.mkstemp(suffix=".docx")
        with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(fh, "w") as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("word/document.xml", DOC.format(body=""))
            z.writestr("word/_rels/document.xml.rels",
                       RELS.format(rels=AF.format(target="relev.xml")))
            z.writestr("word/relev.xml", b"{\\rtf1 hello}")
        self.addCleanup(os.unlink, path)
        f = document_facts(path)
        self.assertEqual(f["content_type_lies"],
                         [{"extension": "xml",
                           "declared": "application/rtf"}])
        self.assertEqual(f["embedded_objects"][0]["verdict"],
                         "altchunk_imports_rtf_on_open")
        self.assertIn("declared_content_type_lie_suspect", f["issues"])

    def test_wrapper_mostly_embedded_payload(self):
        big = b"{\\rtf1 " + b"x" * (2 * 1024 * 1024) + b"}"
        f = self.facts({"word/etti.rtf": big},
                       rels=AF.format(target="etti.rtf"))
        self.assertTrue(f["wrapper_mostly_embedded_payload"])
        self.assertGreaterEqual(f["embedded_byte_share"], 0.5)
        self.assertIn("wrapper_document_mostly_embedded_payload",
                      f["issues"])

    def test_activex_part_ranked(self):
        f = self.facts({"word/activeX/activeX1.bin": b"\x00" * 32})
        self.assertEqual(f["embedded_objects"][0]["verdict"],
                         "activex_control_part")
        self.assertEqual(f["ooxml_embedded_rank"], 4)


if __name__ == "__main__":
    unittest.main()
