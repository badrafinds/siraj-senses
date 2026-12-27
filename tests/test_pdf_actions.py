"""PDF action ladder: type x trigger, hex-name deobfuscation."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import document_facts

BASE = (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Count 1 >> endobj\n")


def _pdf(extra):
    fd, path = tempfile.mkstemp(suffix=".pdf")
    with os.fdopen(fd, "wb") as f:
        f.write(BASE + extra + b"\ntrailer << >>\n%%EOF\n")
    return path


class PdfActions(unittest.TestCase):
    def facts(self, extra):
        path = _pdf(extra)
        self.addCleanup(os.unlink, path)
        return document_facts(path)

    def test_uri_hyperlink_click_only(self):
        f = self.facts(b"3 0 obj << /Type /Annot /Subtype /Link "
                       b"/A << /S /URI /URI (https://example.org/x) >> "
                       b">> endobj")
        self.assertEqual(f["pdf_action_risk"], "uri_hyperlink_click_only")
        self.assertFalse(f["pdf_fires_without_click"])
        self.assertEqual(f["uri_targets"][0]["host"], "example.org")

    def test_uri_under_open_action_fires_without_click(self):
        f = self.facts(b"3 0 obj << /OpenAction << /S /URI "
                       b"/URI (https://login.example.net/a?tok=s3cret) "
                       b">> >> endobj")
        self.assertEqual(f["pdf_action_rank"], 4)
        self.assertTrue(f["pdf_fires_without_click"])
        self.assertTrue(f["uri_targets"][0]["query_present"])
        self.assertNotIn("s3cret", str(f))

    def test_launch_top_rank(self):
        f = self.facts(b"3 0 obj << /A << /S /Launch /F (run.cmd) >> "
                       b">> endobj")
        self.assertEqual((f["pdf_action_risk"], f["pdf_action_rank"]),
                         ("launch_action_runs_program", 5))
        self.assertIn("pdf_launch_action_do_not_open", f["issues"])

    def test_hex_obfuscated_javascript_caught(self):
        f = self.facts(b"3 0 obj << /OpenAction << /S /J#61vaScript "
                       b"/J#53 (app.alert()) >> >> endobj")
        self.assertIn("/JavaScript", f["active_content"])
        self.assertIn("/JavaScript", f["obfuscated_active_names"])
        self.assertEqual(f["pdf_action_rank"], 5)
        self.assertIn("pdf_obfuscated_active_names_evasion", f["issues"])

    def test_submit_form_interaction_rank(self):
        f = self.facts(b"3 0 obj << /A << /S /SubmitForm "
                       b"/F (https://collect.example.net/) >> >> endobj")
        self.assertEqual(f["pdf_action_rank"], 3)
        self.assertFalse(f["pdf_fires_without_click"])

    def test_plain_navigation_benign(self):
        f = self.facts(b"3 0 obj << /A << /S /GoTo /D [2 0 R /Fit] >> "
                       b">> endobj")
        self.assertIsNone(f["pdf_action_risk"])
        self.assertEqual(f["pdf_actions"], {"GoTo": 1})

    def test_clean_pdf_no_actions(self):
        f = self.facts(b"")
        self.assertEqual((f["pdf_actions"], f["pdf_action_rank"]), ({}, 0))
        self.assertEqual(f["obfuscated_active_names"], [])
        self.assertTrue(f["parse_ready"])

    def test_action_census_counts(self):
        f = self.facts(b"3 0 obj << /A << /S /URI /URI (https://a.org/) "
                       b">> /B << /S /URI /URI (https://b.org/) >> "
                       b">> endobj")
        self.assertEqual(f["pdf_actions"]["URI"], 2)
        self.assertEqual(f["uri_target_count"], 2)


if __name__ == "__main__":
    unittest.main()
