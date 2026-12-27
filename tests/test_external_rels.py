"""External relationships: fetch-on-open ladder, redacted targets."""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import document_facts

REL = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.'
       'openxmlformats.org/package/2006/relationships">{}</Relationships>')


def _docx(parts):
    fd, path = tempfile.mkstemp(suffix=".docx")
    os.close(fd)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", "<w:document/>")
        for name, body in parts.items():
            z.writestr(name, body)
    return path


def _rel(rtype, target, mode="External"):
    return (f'<Relationship Id="r1" Type="http://schemas.openxmlformats'
            f'.org/officeDocument/2006/relationships/{rtype}" '
            f'Target="{target}" TargetMode="{mode}"/>')


class ExternalRels(unittest.TestCase):
    def facts(self, parts):
        path = _docx(parts)
        self.addCleanup(os.unlink, path)
        return document_facts(path)

    def test_remote_template_top_rank_redacted(self):
        f = self.facts({"word/_rels/settings.xml.rels": REL.format(_rel(
            "attachedTemplate",
            "https://user:secret@evil.example/t.dotm?tok=abc#x"))})
        self.assertTrue(f["phone_home_on_open"])
        self.assertEqual(f["fetch_on_open_risk"],
                         "remote_template_fetch_on_open")
        r = f["external_relationships"][0]
        self.assertEqual((r["host"], r["path_extension"]),
                         ("evil.example", ".dotm"))
        self.assertTrue(r["query_present"] and r["userinfo_present"])
        self.assertNotIn("secret", str(f))
        self.assertNotIn("tok=abc", str(f))
        self.assertIn("remote_template_relationship_do_not_open_in_office",
                      f["issues"])
        self.assertTrue(f["parse_ready"])   # extraction never fetches

    def test_hyperlink_click_only_not_phone_home(self):
        f = self.facts({"word/_rels/document.xml.rels": REL.format(_rel(
            "hyperlink", "https://example.org/page"))})
        self.assertFalse(f["phone_home_on_open"])
        self.assertIsNone(f["fetch_on_open_risk"])
        self.assertEqual(f["external_relationship_count"], 1)

    def test_external_image_tracking(self):
        f = self.facts({"word/_rels/document.xml.rels": REL.format(_rel(
            "image", "https://tracker.example/pixel.png?id=42"))})
        self.assertEqual(f["fetch_on_open_risk"],
                         "external_image_tracking_on_render")
        self.assertIn("external_image_tracking_pixel_suspect", f["issues"])

    def test_unc_smb_credential_leak_outranks(self):
        f = self.facts({"word/_rels/document.xml.rels": REL.format(
            _rel("hyperlink", r"\\files.evil.example\share\a.docx"))})
        r = f["external_relationships"][0]
        self.assertEqual(r["kind"], "unc_smb_credential_leak_suspect")
        self.assertEqual(r["host"], "files.evil.example")
        self.assertTrue(f["phone_home_on_open"])

    def test_internal_rels_ignored_and_clean_docx(self):
        f = self.facts({"word/_rels/document.xml.rels": REL.format(_rel(
            "image", "media/image1.png", mode="Internal"))})
        self.assertEqual(f["external_relationship_count"], 0)
        self.assertFalse(f["phone_home_on_open"])
        self.assertEqual(f["rels_parts_scanned"], 1)

    def test_doctype_rels_refused_named(self):
        f = self.facts({"word/_rels/settings.xml.rels":
                        "<!DOCTYPE x [<!ENTITY e 'x'>]>" + REL.format(
                            _rel("attachedTemplate", "https://e.example/t"))})
        self.assertEqual(f["external_relationship_count"], 0)
        self.assertEqual(f["rels_parts_skipped_capped_or_unparseable"], 1)
        self.assertIn("some_rels_parts_not_scanned_capped", f["issues"])

    def test_excel_external_link_dde_census(self):
        fd, path = tempfile.mkstemp(suffix=".xlsx")
        os.close(fd)
        self.addCleanup(os.unlink, path)
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
            z.writestr("xl/externalLinks/externalLink1.xml",
                       "<externalLink><ddeLink ddeService='cmd'/>"
                       "<oleLink/></externalLink>")
            z.writestr("xl/_rels/workbook.xml.rels", REL.format(_rel(
                "externalLink", "https://evil.example/book.xlsx")))
        f = document_facts(path)
        self.assertEqual(f["dde_link_descriptors"], 1)
        self.assertEqual(f["ole_link_descriptors"], 1)
        self.assertEqual(f["fetch_on_open_risk"], "external_workbook_link")
        self.assertIn("external_data_link_do_not_update_on_open", f["issues"])

    def test_ladder_order_template_above_image_above_link(self):
        f = self.facts({"word/_rels/document.xml.rels": REL.format(
            _rel("hyperlink", "https://a.example/") +
            _rel("image", "https://b.example/p.png") +
            _rel("attachedTemplate", "https://c.example/t.dotm"))})
        ranks = [r["rank"] for r in f["external_relationships"]]
        self.assertEqual(ranks, sorted(ranks, reverse=True))
        self.assertEqual(f["external_relationships"][0]["host"],
                         "c.example")


if __name__ == "__main__":
    unittest.main()
