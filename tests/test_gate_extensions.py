"""Gate extensions: speak mirror + sayability, stream silence
gate, scanned-PDF census + OCR route on empty extraction."""
import json
import os
import pathlib
import sys
import tempfile
import unittest
import wave
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import dispatch, document_facts, speech_text_facts
from siraj_senses.pipeline import Senses
from siraj_senses.streaming import SpeechSegment, listen_stream


def write_pdf(body):
    f = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    f.write(b"%PDF-1.7\n" + body + b"\n%%EOF\n")
    f.close()
    return f.name


SCAN = (b"1 0 obj << /Type /Page /Resources << /XObject "
        b"<< /Im0 2 0 R >> >> >> endobj\n"
        b"2 0 obj << /Type /XObject /Subtype /Image /Width 2400 "
        b"/Height 3300 >> endobj")
TEXT = (b"1 0 obj << /Type /Page >> endobj\n"
        b"2 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b">> endobj\n"
        b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier "
        b">> endobj")


class ScannedCensusTests(unittest.TestCase):
    def test_pure_scan_images_no_fonts_ocr_route(self):
        f = document_facts(write_pdf(SCAN))
        self.assertEqual(f["image_xobjects"], 1)
        self.assertEqual(f["font_objects"], 0)
        self.assertEqual(f["extraction_route"],
                         "scanned_likely_ocr_route")
        self.assertIn("pdf_scanned_likely_no_text_layer_ocr_route",
                      f["issues"])

    def test_one_font_is_scanner_stamp_still_scan(self):
        f = document_facts(write_pdf(
            SCAN + b"\n9 0 obj << /Type /Font >> endobj"))
        self.assertEqual(f["font_objects"], 1)
        self.assertEqual(f["extraction_route"],
                         "scanned_likely_ocr_route")

    def test_images_plus_fonts_mixed_text_first(self):
        f = document_facts(write_pdf(SCAN + b"\n" + TEXT))
        self.assertEqual(f["extraction_route"],
                         "mixed_or_searchable_scan_text_first_"
                         "ocr_if_empty")

    def test_fonts_no_images_text_route(self):
        f = document_facts(write_pdf(TEXT))
        self.assertEqual(f["extraction_route"], "text_route")
        self.assertEqual(f["embedded_font_files"], 0)

    def test_blank_no_text_no_image_ocr_wasted(self):
        f = document_facts(write_pdf(b"1 0 obj << /Type /Page >> endobj"))
        self.assertEqual(f["extraction_route"],
                         "no_text_no_image_blank_or_vector_ocr_wasted")

    def test_object_streams_downgrade_verdict_to_possible(self):
        f = document_facts(write_pdf(
            SCAN + b"\n5 0 obj << /Type /ObjStm >> endobj"))
        self.assertIn("scanned_possible", f["extraction_route"])
        self.assertIn("object_streams_may_hide", f["census_basis"])


class OcrRouteCorroborationTests(unittest.TestCase):
    def _read(self, pdf, markdown):
        senses = Senses()
        senses._reader = mock.Mock()
        senses._reader.read.return_value = {
            "markdown": markdown, "chars": len(markdown),
            "event": {"modality": "text", "label": "document",
                      "confidence": 1.0, "text": markdown[:2000],
                      "source": "markitdown"}}
        return senses.read_document(pdf)

    def test_scan_plus_empty_markdown_names_ocr_route(self):
        out = self._read(write_pdf(SCAN), "  \n 3 \n")
        self.assertEqual(out["route"]["next"],
                         "ocr_route_no_text_layer")
        self.assertIn("senses_look", out["route"]["hint"])

    def test_mixed_plus_real_markdown_no_route(self):
        out = self._read(write_pdf(SCAN + b"\n" + TEXT),
                         "# Invoice\n" + "real text " * 20)
        self.assertNotIn("route", out)

    def test_text_route_empty_is_not_called_a_scan(self):
        out = self._read(write_pdf(TEXT), "")
        self.assertEqual(out["route"]["next"],
                         "empty_extraction_not_a_scan_verdict")


class SayabilityTests(unittest.TestCase):
    def test_plain_control_text_is_clean(self):
        f = speech_text_facts("The meeting moved to Tuesday morning. "
                              "Bring the printed report with you.")
        self.assertEqual(f["issues"], [])
        self.assertEqual(f["verdict"], "ready_plain_text")
        self.assertFalse(f["rewritten"])

    def test_risky_spans_named_with_offsets(self):
        text = "Dr. Smith paid $49.99, up 12% since 03/04/2026."
        f = speech_text_facts(text)
        kinds = {x["kind"] for x in f["findings"]}
        self.assertIn("abbreviation_period_may_end_sentence", kinds)
        self.assertIn("currency_symbol_read_literally", kinds)
        self.assertIn("percent_symbol_read_literally", kinds)
        self.assertIn("slash_fraction_or_date_ambiguous", kinds)
        for x in f["findings"]:
            self.assertTrue(text.startswith(x["match"], x["start"]))

    def test_empty_and_url(self):
        self.assertIn("empty_text_nothing_to_say",
                      speech_text_facts("  ")["issues"])
        f = speech_text_facts("See https://example.com/a-b for details.")
        self.assertIn("url_or_email_read_symbol_by_symbol",
                      f["issues"])


class SpeakDegradationTests(unittest.TestCase):
    def _voice(self):
        d = tempfile.mkdtemp()
        v = os.path.join(d, "en_US-test-medium.onnx")
        pathlib.Path(v).write_bytes(b"fake-onnx")
        pathlib.Path(v + ".json").write_text(json.dumps(
            {"audio": {"sample_rate": 22050}, "num_speakers": 1,
             "language": {"code": "en_US"}}))
        pathlib.Path(os.path.join(d, "en_US-test-medium.MODEL_CARD")
                     ).write_text("License: CC-BY 4.0\n")
        return v

    def test_speak_without_piper_facts_hint_no_fake_wav(self):
        out_wav = os.path.join(tempfile.mkdtemp(), "out.wav")
        out = dispatch("senses_speak", {
            "text": "Dr. Smith paid $5.", "voice_path": self._voice(),
            "out_wav": out_wav, "license_checked": True})
        if out["wav_created"]:      # piper installed in this env
            self.assertEqual(out["senses_ran"], ["piper"])
            self.assertTrue(os.path.isfile(out_wav))
        else:
            self.assertEqual(out["senses_ran"], [])
            self.assertEqual(out["missing_senses"][0]["sense"],
                             "piper")
            self.assertIn("pip install",
                          out["missing_senses"][0]["hint"])
            self.assertFalse(os.path.exists(out_wav))
            self.assertIn("none", out["engine"])
        self.assertIn("abbreviation_period_may_end_sentence",
                      out["text_facts"]["issues"])
        self.assertEqual(out["voice"]["sample_rate"], 22050)


class StreamGateTests(unittest.TestCase):
    def test_silence_segment_never_reaches_transcriber(self):
        seg = SpeechSegment(start=0.0, end=1.0, pcm=b"\0\0" * 16000,
                            sample_rate=16000, peak_rms=0.0)

        class OneVad:
            def feed(self, chunk):
                return [seg] if chunk else []

            def flush(self):
                return []

        called = []
        items = list(listen_stream([b"\0\0" * 1600],
                                   transcriber=lambda s: called.append(s),
                                   vad=OneVad()))
        self.assertEqual(called, [])
        self.assertEqual([i["type"] for i in items],
                         ["segment", "gate"])
        self.assertEqual(items[1]["gate"]["gate"], "pre_asr")

    def test_silent_stream_file_gate_named(self):
        f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        with wave.open(f.name, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\0\0" * 16000)
        out = Senses().listen_stream_file(f.name, transcribe=True)
        self.assertEqual(out["segments"], [])
        self.assertFalse(out["transcribed"])
        self.assertEqual(out["gates"][0]["gate"], "pre_asr")


if __name__ == "__main__":
    unittest.main()
