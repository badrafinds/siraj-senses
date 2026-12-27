"""Document sense gates. Real MarkItDown conversion runs only where the
optional [documents] extra is installed; everywhere else the gates and
the honest install-hint path are what must hold."""
import importlib.util
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
import os
import tempfile
import unittest
from unittest import mock

from siraj_senses.adapters import InstallHint
from siraj_senses.adapters import documents
from siraj_senses.adapters.documents import DocumentRefused, MarkItDownReader
from siraj_senses.tools import dispatch, tool_schemas

HTML = ("<html><head><title>Invoice</title></head><body>"
        "<h1>Total</h1><p>4,900 DZD</p></body></html>")


class _Result:
    markdown = "# Total\n\n4,900 DZD\n"
    title = "Invoice"


class _FakeConverter:
    def __init__(self):
        self.seen = None

    def convert_local(self, path):
        self.seen = path
        return _Result()


class DocumentGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.html = os.path.join(self.tmp.name, "invoice.html")
        with open(self.html, "w") as fh:
            fh.write(HTML)

    def tearDown(self):
        self.tmp.cleanup()

    def test_schema_and_registry(self):
        self.assertIn("senses_read_document",
                      [t["name"] for t in tool_schemas()])
        doctor = dispatch("senses_doctor")["adapters"]
        entry = [a for a in doctor if a["name"] == "markitdown"]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["sense"], "read")
        self.assertIn("SAFE-WITH-CAUTION", entry[0]["audit"])

    def test_read_via_injected_converter(self):
        fake = _FakeConverter()
        out = MarkItDownReader(converter_factory=lambda: fake).read(self.html)
        self.assertEqual(fake.seen, self.html)
        self.assertIn("4,900 DZD", out["markdown"])
        self.assertEqual(out["title"], "Invoice")
        self.assertEqual(out["event"]["modality"], "text")
        self.assertEqual(out["engine"], "markitdown (local only)")

    def test_production_factory_never_enables_cloud(self):
        captured = {}

        class FakeMarkItDown:
            def __init__(self, **kwargs):
                captured.update(kwargs)

            def convert_local(self, path):
                return _Result()

        fake_module = mock.Mock(MarkItDown=FakeMarkItDown)
        with mock.patch.object(documents, "load",
                               return_value=fake_module) as load:
            MarkItDownReader().read(self.html)
        load.assert_called_once_with("markitdown", documents.INSTALL_HINT)
        self.assertEqual(captured,
                         {"enable_plugins": False, "exiftool_path": ""})
        for cloud in ("llm_client", "docintel_endpoint", "cu_endpoint"):
            self.assertNotIn(cloud, captured)

    def test_urls_refused(self):
        for url in ("https://example.com/a.pdf", "http://127.0.0.1/a.pdf",
                    "data:text/plain;base64,SGVsbG8=", "file:///etc/passwd"):
            with self.assertRaises(DocumentRefused):
                MarkItDownReader().read(url)
            out = dispatch("senses_read_document", {"document_path": url})
            self.assertEqual(out["error"], "document_refused")

    def test_audio_and_images_refused(self):
        for name in ("call.mp3", "voice.wav", "photo.png", "clip.mp4"):
            path = os.path.join(self.tmp.name, name)
            with open(path, "wb") as fh:
                fh.write(b"x")
            with self.assertRaises(DocumentRefused):
                MarkItDownReader().read(path)

    def test_size_cap_and_missing_file(self):
        with self.assertRaises(DocumentRefused):
            MarkItDownReader().read(self.html, max_bytes=4)
        out = dispatch("senses_read_document",
                       {"document_path": "/no/such/file.pdf"})
        self.assertEqual(out["error"], "document_not_found")

    def test_missing_dependency_is_install_hint_not_fake(self):
        with mock.patch.object(
                documents, "load",
                side_effect=InstallHint("missing optional dependency: x")):
            out = dispatch("senses_read_document",
                           {"document_path": self.html})
        # degradation mirror: facts always, named hint, no fake text
        self.assertNotIn("markdown", out)
        self.assertEqual(out["senses_ran"], [])
        self.assertEqual(out["missing_senses"][0]["sense"], "markitdown")
        self.assertIn("missing optional dependency",
                      out["missing_senses"][0]["hint"])
        self.assertTrue(out["document"]["parse_ready"])

    @unittest.skipUnless(importlib.util.find_spec("markitdown"),
                         "optional [documents] extra not installed")
    def test_real_conversion_of_html_fixture(self):
        out = MarkItDownReader().read(self.html)
        self.assertIn("Total", out["markdown"])
        self.assertIn("4,900 DZD", out["markdown"])


if __name__ == "__main__":
    unittest.main()
