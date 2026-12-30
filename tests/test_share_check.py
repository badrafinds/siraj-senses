"""share_check: one gate for any file, magic over extension."""
import io
import pathlib
import sqlite3
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]
                       / "src"))
from siraj_senses import share_check, dispatch  # noqa: E402
from siraj_senses.cli import main as cli_main  # noqa: E402

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


class ShareCheck(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = pathlib.Path(self.dir.name)

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return str(path)

    def test_clean_png_routes_to_image_census(self):
        out = share_check(str(FIXTURES / "photo.png"))
        self.assertEqual(out["detected_format"], "png")
        self.assertEqual(out["routed_to"], "senses_image_facts")
        self.assertFalse(out["extension_mismatch"])
        self.assertIn(out["verdict"],
                      ("clean_to_share", "share_with_note",
                       "inspect_before_sharing"))
        self.assertIsNotNone(out["facts"])

    def test_lying_extension_escalates(self):
        elf = (b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
               + b"\x00" * 48)
        out = share_check(self.write("photo.jpg", elf))
        self.assertEqual(out["detected_format"], "elf")
        self.assertTrue(out["extension_mismatch"])
        self.assertTrue(any("extension_claims_image" in r
                            for r in out["reasons"]))
        self.assertNotIn(out["verdict"],
                         ("clean_to_share", "share_with_note"))

    def test_unknown_binary_is_never_clean(self):
        out = share_check(self.write(
            "mystery.png", bytes(range(256)) * 4))
        self.assertEqual(out["verdict"], "unknown_inspect_first")
        self.assertIsNone(out["routed_to"])
        self.assertTrue(out["extension_mismatch"])

    def test_empty_file_is_unknown_not_clean(self):
        out = share_check(self.write("empty.zip", b""))
        self.assertEqual(out["detected_format"], "empty")
        self.assertEqual(out["verdict"], "unknown_inspect_first")

    def test_zip_with_comment_routes_to_archive(self):
        path = self.root / "share.zip"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("a.txt", "hello")
            z.comment = b"made on my machine"
        out = share_check(str(path))
        self.assertEqual(out["detected_format"], "zip")
        self.assertEqual(out["routed_to"], "senses_archive_facts")
        self.assertTrue(out["reasons"])

    def test_ooxml_zip_routes_to_document_not_archive(self):
        out = share_check(str(FIXTURES / "invoice.docx"))
        self.assertEqual(out["detected_format"], "ooxml")
        self.assertEqual(out["routed_to"], "senses_document_facts")
        self.assertFalse(out["extension_mismatch"])

    def test_pdf_routes_to_document(self):
        out = share_check(str(FIXTURES / "invoice.pdf"))
        self.assertEqual(out["detected_format"], "pdf")
        self.assertEqual(out["family"], "document")

    def test_sqlite_routes_by_magic_without_extension(self):
        path = self.root / "app-data"
        con = sqlite3.connect(path)
        con.execute("create table t (x)")
        con.commit()
        con.close()
        out = share_check(str(path))
        self.assertEqual(out["detected_format"], "sqlite")
        self.assertEqual(out["routed_to"], "senses_sqlite_facts")
        self.assertFalse(out["extension_mismatch"])

    def test_tar_gz_routes_to_tar(self):
        path = self.root / "bundle.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            info = tarfile.TarInfo("a.txt")
            data = b"hello"
            info.size = len(data)
            info.uname = "someone"
            tar.addfile(info, io.BytesIO(data))
        out = share_check(str(path))
        self.assertEqual(out["family"], "tar")
        self.assertEqual(out["routed_to"], "senses_tar_facts")

    def test_text_is_share_with_note_never_clean(self):
        out = share_check(self.write("notes.txt", b"hello\nworld\n"))
        self.assertEqual(out["detected_format"], "text")
        self.assertEqual(out["verdict"], "share_with_note")
        self.assertIn("document_content_not_judged_by_census",
                      out["reasons"])

    def test_wav_routes_to_audio(self):
        out = share_check(str(FIXTURES / "tone.wav"))
        self.assertEqual(out["detected_format"], "wav")
        self.assertEqual(out["routed_to"], "senses_audio_facts")

    def test_missing_file_raises_and_dispatch_reports(self):
        with self.assertRaises(FileNotFoundError):
            share_check(str(self.root / "nope.bin"))
        out = dispatch("senses_share_check",
                       {"file_path": str(self.root / "nope.bin")})
        self.assertEqual(out["error"], "file_not_found")

    def test_dispatch_tool_round_trip(self):
        out = dispatch("senses_share_check",
                       {"file_path": str(FIXTURES / "photo.png")})
        self.assertEqual(out["detected_format"], "png")
        self.assertIn("verdict", out)

    def test_cli_brief_exit_code_gates_batch(self):
        good = self.write("notes.txt", b"hello\n")
        bad = self.write("photo.jpg",
                         b"\x7fELF" + bytes([2, 1, 1, 0])
                         + b"\x00" * 56)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["share-check", "--brief", good])
        self.assertEqual(code, 0)
        self.assertIn("share_with_note", buf.getvalue())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["share-check", "--brief", good, bad])
        self.assertEqual(code, 1)
        self.assertIn("elf", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
