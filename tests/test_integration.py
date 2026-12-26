"""Integration: real fixtures, document -> journal -> fusion -> replay,
energy VAD on a real WAV. Real MarkItDown conversion runs where the
[documents] extra is installed (CI has a job for it); the wiring is
also proven with an injected converter so it holds everywhere."""
import importlib.util
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import EventJournal, SenseEvent, Modality, fuse
from siraj_senses.adapters.documents import MarkItDownReader
from siraj_senses.adapters.ears import EnergyVad
from siraj_senses.pipeline import Senses
from siraj_senses.tools import dispatch, tool_schemas

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
HAS_MARKITDOWN = importlib.util.find_spec("markitdown") is not None


class _Result:
    markdown = "# Invoice\n\nTotal: 4,900 DZD\n"
    title = "Invoice"


class _FakeConverter:
    def convert_local(self, path):
        return _Result()


def _fake_senses(journal=None):
    senses = Senses(journal=journal)
    senses._reader = MarkItDownReader(converter_factory=_FakeConverter)
    return senses


class FixtureTests(unittest.TestCase):
    def test_fixtures_are_real_files(self):
        for name in ("invoice.html", "invoice.docx", "invoice.pdf",
                     "tone.wav"):
            path = FIXTURES / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 100, name)
        self.assertTrue((FIXTURES / "invoice.pdf")
                        .read_bytes().startswith(b"%PDF-"))
        self.assertTrue((FIXTURES / "invoice.docx")
                        .read_bytes().startswith(b"PK"))


class EnergyVadTests(unittest.TestCase):
    def test_tone_window_found_in_real_wav(self):
        events = EnergyVad().segments(str(FIXTURES / "tone.wav"))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].source, "energy-vad-stdlib")
        self.assertAlmostEqual(events[0].start, 1.0, delta=0.1)
        self.assertAlmostEqual(events[0].end, 2.0, delta=0.1)

    def test_vad_tool_dispatch(self):
        self.assertIn("senses_vad", [t["name"] for t in tool_schemas()])
        out = dispatch("senses_vad",
                       {"audio_path": str(FIXTURES / "tone.wav")})
        self.assertEqual(len(out["events"]), 1)
        self.assertEqual(out["events"][0]["modality"], "voice_activity")

    def test_vad_missing_file_is_error_data_not_traceback(self):
        out = dispatch("senses_vad", {"audio_path": "/no/such/call.wav"})
        self.assertEqual(out["error"], "audio_not_found")

    def test_vad_non_wav_file_is_error_data_not_traceback(self):
        out = dispatch("senses_vad",
                       {"audio_path": str(FIXTURES / "invoice.html")})
        self.assertEqual(out["error"], "audio_unreadable")


class DocumentFusionTests(unittest.TestCase):
    def test_read_journal_fuse_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = EventJournal(os.path.join(tmp, "j.db"))
            senses = _fake_senses(journal)
            ocr = SenseEvent(Modality.OCR, "text", 0.98,
                             text="Total: 4,900 DZD",
                             bbox=(0.2, 0.7, 0.6, 0.8), source="test")
            out = senses.read_document(str(FIXTURES / "invoice.html"),
                                       session="inv1", extra_events=[ocr])
            self.assertIn("4,900 DZD", out["markdown"])
            self.assertEqual(out["journal"],
                             {"session": "inv1", "recorded": 2})
            fusion = out["fusion"]
            self.assertEqual(fusion["summary"]["documents"], 1)
            self.assertIn("4,900 DZD",
                          fusion["summary"]["document_text"])
            # OCR text grounded in the document it appears in
            self.assertEqual(len(fusion["document_links"]), 1)
            self.assertEqual(fusion["document_links"][0]["text"],
                             "Total: 4,900 DZD")
            replay = journal.replay("inv1")
            self.assertEqual(replay["summary"]["documents"], 1)
            self.assertEqual(len(replay["document_links"]), 1)
            journal.close()

    def test_fuse_document_summary_without_journal(self):
        doc = SenseEvent(Modality.TEXT, "document", 1.0,
                         text="# Invoice\n\nTotal: 4,900 DZD",
                         source="markitdown",
                         meta={"path": "invoice.html"})
        out = fuse([doc])
        self.assertEqual(out["summary"]["documents"], 1)
        self.assertEqual(out["document_links"], [])

    @unittest.skipUnless(HAS_MARKITDOWN,
                         "optional [documents] extra not installed")
    def test_real_conversion_all_fixture_formats(self):
        for name in ("invoice.html", "invoice.docx", "invoice.pdf"):
            out = MarkItDownReader().read(str(FIXTURES / name))
            self.assertIn("Invoice", out["markdown"], name)
            self.assertIn("4,900 DZD", out["markdown"], name)

    @unittest.skipUnless(HAS_MARKITDOWN,
                         "optional [documents] extra not installed")
    def test_dispatch_read_with_journal_then_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "j.db")
            out = dispatch("senses_read_document", {
                "document_path": str(FIXTURES / "invoice.docx"),
                "journal_path": db, "session": "docx1"})
            self.assertIn("4,900 DZD", out["markdown"])
            self.assertEqual(out["journal"]["session"], "docx1")
            self.assertEqual(out["fusion"]["summary"]["documents"], 1)
            replay = dispatch("senses_replay",
                              {"session": "docx1", "journal_path": db})
            self.assertEqual(replay["summary"]["documents"], 1)
            self.assertIn("4,900 DZD",
                          replay["summary"]["document_text"])


if __name__ == "__main__":
    unittest.main()
