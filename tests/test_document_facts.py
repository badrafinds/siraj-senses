"""Zero-model documents: container facts before any parser runs."""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import dispatch, document_facts, tool_schemas  # noqa: E402


def write(data, suffix):
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    f.write(data)
    f.close()
    return f.name


def make_zip(parts, suffix=".docx"):
    path = write(b"", suffix)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts:
            z.writestr(name, data)
    return path


CORE = (b'<?xml version="1.0"?><cp:coreProperties '
        b'xmlns:cp="x" xmlns:dc="y" xmlns:dcterms="z">'
        b'<dc:title>Invoice</dc:title><dc:creator>Siraj</dc:creator>'
        b'<dcterms:created>2026-12-27T00:00:00Z</dcterms:created>'
        b'</cp:coreProperties>')

PDF = (b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
       b"2 0 obj << /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >> endobj\n"
       b"3 0 obj << /Type /Page /Parent 2 0 R >> endobj\n"
       b"4 0 obj << /Type /Page /Parent 2 0 R >> endobj\n"
       b"trailer << /Root 1 0 R >>\nstartxref\n0\n%%EOF\n")


class Pdf(unittest.TestCase):
    def test_pages_tree_count_and_ready(self):
        f = document_facts(write(PDF, ".pdf"))
        self.assertEqual((f["format"], f["pdf_version"]), ("pdf", "1.7"))
        self.assertEqual((f["page_count"], f["page_count_basis"]),
                         (2, "pages_tree_count"))
        self.assertTrue(f["parse_ready"])
        self.assertEqual(f["active_content_scan"], "raw_names_plus_hex_deobfuscated")

    def test_encrypted_active_and_revision(self):
        evil = PDF + (b"5 0 obj << /OpenAction << /S /JavaScript "
                      b"/JS (app.alert()) >> >> endobj\n"
                      b"trailer << /Encrypt 6 0 R >>\n%%EOF\n")
        f = document_facts(write(evil, ".pdf"))
        self.assertTrue(f["encrypted"])
        self.assertEqual(f["revisions"], 2)
        self.assertIn("/JavaScript", f["active_content"])
        self.assertFalse(f["parse_ready"])

    def test_truncated_and_lying_extension(self):
        f = document_facts(write(PDF.replace(b"%%EOF", b""), ".docx"))
        self.assertTrue(f["truncated"])
        self.assertTrue(f["extension_mismatch"])
        self.assertFalse(f["parse_ready"])


class ZipKinds(unittest.TestCase):
    def test_docx_core_properties(self):
        path = make_zip([("[Content_Types].xml", "<Types/>"),
                         ("word/document.xml", "<w:document/>"),
                         ("docProps/core.xml", CORE)])
        f = document_facts(path)
        self.assertEqual(f["format"], "docx")
        self.assertEqual(f["core_properties"]["title"], "Invoice")
        self.assertTrue(f["parse_ready"])
        self.assertFalse(f["extension_mismatch"])

    def test_macro_under_macro_free_extension(self):
        path = make_zip([("xl/workbook.xml", "<workbook/>"),
                         ("xl/vbaProject.bin", b"\xd0\xcf\x11\xe0")],
                        suffix=".xlsx")
        f = document_facts(path)
        self.assertEqual(f["format"], "xlsx")
        self.assertTrue(f["extension_mismatch"])
        self.assertIn("macro_project_under_macro_free_extension",
                      f["issues"])
        self.assertTrue(f["parse_ready"])  # extractor runs no macros

    def test_zip_bomb_shape_not_extracted(self):
        path = make_zip([("word/document.xml", b"\0" * (55 * 1024 * 1024))])
        f = document_facts(path)
        self.assertTrue(f["zip_bomb_suspect"])
        self.assertGreater(f["compression_ratio"], 100)
        self.assertFalse(f["parse_ready"])

    def test_traversal_and_duplicates(self):
        # Duplicate entry is the fixture under test; zipfile warns
        # on writing it. Expect that warning explicitly so the
        # suite stays clean under `python -W error` (CI).
        with self.assertWarnsRegex(UserWarning, "Duplicate name: 'a.txt'"):
            path = make_zip([("../evil.txt", "x"), ("a.txt", "1"),
                             ("a.txt", "2")], suffix=".zip")
        f = document_facts(path)
        self.assertEqual(f["traversal_entries"], ["../evil.txt"])
        self.assertEqual(f["duplicate_entries"], ["a.txt"])

    def test_epub_and_core_doctype_refused(self):
        path = make_zip([("mimetype", "application/epub+zip"),
                         ("META-INF/container.xml", "<container/>"),
                         ("docProps/core.xml",
                          b"<!DOCTYPE x [<!ENTITY e 'boom'>]><x/>")],
                        suffix=".epub")
        f = document_facts(path)
        self.assertEqual(f["format"], "epub")
        self.assertIn("core_props_doctype_refused", f["issues"])


class OtherFormats(unittest.TestCase):
    def test_ole2_named_not_inspected(self):
        f = document_facts(write(bytes.fromhex("d0cf11e0a1b11ae1") +
                                 b"\0" * 100, ".doc"))
        self.assertEqual(f["format"], "ole2")
        self.assertIn("legacy_ole2_macros_possible_not_inspected",
                      f["issues"])

    def test_text_utf16_lines(self):
        f = document_facts(write("one\ntwo three\n".encode("utf-16"),
                                 ".txt"))
        self.assertEqual((f["format"], f["encoding"]), ("text", "utf-16"))
        self.assertEqual(f["lines"], 2)
        self.assertTrue(f["parse_ready"])

    def test_unknown_binary_and_empty(self):
        self.assertIsNone(document_facts(
            write(b"\x89\x00\xff\xfe\x01\x02", ".bin"))["format"])
        self.assertIn("empty_file",
                      document_facts(write(b"", ".txt"))["issues"])

    def test_tool_dispatch_and_missing(self):
        self.assertIn("senses_document_facts",
                      {t["name"] for t in tool_schemas()})
        out = dispatch("senses_document_facts",
                       {"document_path": write(PDF, ".pdf")})
        self.assertEqual(out["page_count"], 2)
        missing = dispatch("senses_document_facts",
                           {"document_path": "/no/such/file.pdf"})
        self.assertEqual(missing["error"], "document_not_found")
        with self.assertRaises(FileNotFoundError):
            document_facts("/no/such/file.pdf")


if __name__ == "__main__":
    unittest.main()
