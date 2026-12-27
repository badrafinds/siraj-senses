"""Embedded-file payload ladder: extension x disguise x opener."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import document_facts

BASE = (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Count 1 >> endobj\n")


def _spec(name):
    return (b"3 0 obj << /Type /Filespec /F (" + name + b") /UF ("
            + name + b") /EF << /F 4 0 R >> >> endobj\n"
            b"4 0 obj << /Type /EmbeddedFile /Length 4 >> stream\n"
            b"data\nendstream endobj")


class PdfEmbedded(unittest.TestCase):
    def facts(self, extra):
        fd, path = tempfile.mkstemp(suffix=".pdf")
        with os.fdopen(fd, "wb") as f:
            f.write(BASE + extra + b"\ntrailer << >>\n%%EOF\n")
        self.addCleanup(os.unlink, path)
        return document_facts(path)

    def test_pdfa3_xml_data_low_rank(self):
        f = self.facts(_spec(b"invoice.xml")
                       + b"\n5 0 obj << /AFRelationship /Alternative >>"
                         b" endobj")
        self.assertEqual(f["attachment_count"], 1)
        self.assertEqual(f["attachments"][0]["verdict"], "data_attachment")
        self.assertEqual(f["pdf_embedded_rank"], 1)
        self.assertEqual(f["af_relationships"], ["Alternative"])
        self.assertTrue(f["parse_ready"])  # extraction ignores it

    def test_exe_payload_carrier(self):
        f = self.facts(_spec(b"setup.exe"))
        self.assertEqual(f["pdf_embedded_risk"], "embedded_payload_carrier")
        self.assertEqual(f["pdf_embedded_rank"], 5)
        self.assertIn("pdf_embedded_payload_do_not_open_attachment",
                      f["issues"])

    def test_settingcontent_bypass_top_rank(self):
        f = self.facts(_spec(b"invoice.SettingContent-ms"))
        self.assertEqual(f["attachments"][0]["verdict"],
                         "settings_or_shortcut_bypass")
        self.assertEqual(f["pdf_embedded_rank"], 5)

    def test_double_extension_disguise(self):
        f = self.facts(_spec(b"invoice.pdf.exe"))
        self.assertIn("double_extension_disguise",
                      f["attachments"][0]["disguises"])
        self.assertIn("pdf_attachment_name_disguise_suspect", f["issues"])

    def test_macro_and_office_rungs(self):
        self.assertEqual(self.facts(_spec(b"a.docm"))["pdf_embedded_rank"], 4)
        f = self.facts(_spec(b"REMMITANCE.docx"))
        self.assertEqual(f["pdf_embedded_rank"], 3)
        self.assertIn("pdf_embedded_carrier_inspect_before_open",
                      f["issues"])

    def test_payload_plus_javascript_opener_is_dropper(self):
        f = self.facts(_spec(b"payload.docm")
                       + b"\n6 0 obj << /OpenAction << /S /JavaScript "
                         b"/JS (this.exportDataObject()) >> >> endobj")
        self.assertEqual(f["pdf_embedded_risk"],
                         "embedded_payload_with_opener_dropper")
        self.assertEqual(f["pdf_embedded_rank"], 5)

    def test_launch_target_not_mislabelled_attachment(self):
        f = self.facts(b"3 0 obj << /A << /S /Launch /F (run.cmd) >> >>"
                       b" endobj")
        self.assertEqual(f["attachments"], [])
        self.assertIsNone(f["pdf_embedded_risk"])
        self.assertEqual(f["pdf_embedded_rank"], 0)

    def test_hex_utf16_name_and_clean_pdf(self):
        name = "rapport.pdf".encode("utf-16-be")
        hexname = b"FEFF" + name.hex().upper().encode()
        f = self.facts(b"3 0 obj << /Type /Filespec /UF <" + hexname
                       + b"> /EF << /F 4 0 R >> >> endobj")
        self.assertEqual(f["attachments"][0]["name"], "rapport.pdf")
        self.assertEqual(f["attachments"][0]["verdict"],
                         "nested_pdf_uninspected")
        clean = self.facts(b"")
        self.assertEqual((clean["attachment_count"],
                          clean["pdf_embedded_rank"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
