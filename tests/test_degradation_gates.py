"""Degradation mirrors + gates: listen()/read_document() like look().

Facts always, each model sense runs when installed, named hint
when not, digital silence gated before Whisper, parse_ready=false
refused before the parser, crest-aware gain never claiming LUFS.
"""
import math
import pathlib
import struct
import sys
import tempfile
import unittest
import wave
import zipfile
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, dispatch
from siraj_senses.adapters.documents import MarkItDownReader
from siraj_senses.pipeline import Senses


def write_wav(samples, rate=16000):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(f.name, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return f.name


def tone(seconds=0.5, amp=16000, rate=16000):
    return [int(amp * math.sin(2 * math.pi * 440 * i / rate))
            for i in range(int(seconds * rate))]


class GainSuggestionTests(unittest.TestCase):
    def test_quiet_tone_gain_reaches_target_under_ceiling(self):
        # amp 1000: peak ~-30.3 dBFS, RMS ~-33.3 -> +13.3 dB gain,
        # peak lands ~-17, far under the -1 ceiling: not limited.
        g = audio_facts(write_wav(tone(amp=1000)))["gain_suggestion"]
        self.assertFalse(g["peak_limited"])
        self.assertAlmostEqual(g["resulting_rms_dbfs"], -20.0, delta=0.2)
        self.assertLess(g["resulting_peak_dbfs"], -1.0)
        self.assertEqual(g["basis"],
                         "rms_dbfs_not_lufs_no_k_weighting_no_gating")
        self.assertFalse(g["applied"])

    def test_wide_crest_peak_limits_gain_shortfall_named(self):
        # quiet tone + one loud click: crest eats the headroom.
        samples = tone(seconds=1.0, amp=1000)
        samples[8000] = 32000
        g = audio_facts(write_wav(samples))["gain_suggestion"]
        self.assertTrue(g["peak_limited"])
        self.assertGreater(g["loudness_shortfall_db"], 5)
        self.assertAlmostEqual(g["resulting_peak_dbfs"], -1.0, delta=0.2)
        self.assertIn("compression_or_limiting", g["reason"])

    def test_silence_and_clipping_get_no_gain_number(self):
        g = audio_facts(write_wav([0] * 16000))["gain_suggestion"]
        self.assertIsNone(g["suggested_gain_db"])
        self.assertIn("digital_silence", g["reason"])
        g = audio_facts(write_wav([32767, -32768] * 8000))[
            "gain_suggestion"]
        self.assertIsNone(g["suggested_gain_db"])
        self.assertIn("clipped_at_capture", g["reason"])


class ListenDegradationTests(unittest.TestCase):
    def test_listen_without_models_facts_vad_hints(self):
        out = Senses().listen(write_wav(tone(seconds=1.0)))
        self.assertEqual(out["audio"]["format"], "wav")
        self.assertIn("gain_suggestion", out["audio"])
        ran = set(out["senses_ran"])
        missing = {h["sense"] for h in out.get("missing_senses", [])}
        # every sense accounted for: ran or named missing, none fake
        self.assertTrue({"silero-vad", "energy-vad-stdlib"} & ran)
        self.assertTrue("whisper" in ran or "whisper" in missing)
        for h in out.get("missing_senses", []):
            self.assertIn("pip install", h["hint"])

    def test_digital_silence_gated_before_whisper(self):
        senses = Senses()
        senses._ears = mock.Mock()
        out = senses.listen(write_wav([0] * 16000))
        senses._ears.transcribe.assert_not_called()
        self.assertEqual(out["gates"][0]["gate"], "pre_asr")
        self.assertNotIn("whisper", out["senses_ran"])

    def test_listen_missing_file_is_error_data(self):
        out = dispatch("senses_listen",
                       {"audio_path": "/no/such/call.wav"})
        self.assertEqual(out["error"], "audio_not_found")


class ReadDegradationTests(unittest.TestCase):
    def _zip(self, parts, suffix):
        f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
        with zipfile.ZipFile(f.name, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in parts:
                z.writestr(name, data)
        return f.name

    def test_encrypted_pdf_refused_before_parser(self):
        f = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        f.write(b"%PDF-1.7\ntrailer << /Encrypt 6 0 R >>\n%%EOF\n")
        f.close()
        senses = Senses()
        senses._reader = mock.Mock()
        out = senses.read_document(f.name)
        senses._reader.read.assert_not_called()
        self.assertTrue(out["refused"])
        self.assertNotIn("markdown", out)
        self.assertIn("pdf_encrypted_password_or_rights",
                      out["refusal_issues"])

    def test_zip_bomb_shape_refused_before_parser(self):
        bomb = self._zip(
            [("[Content_Types].xml", "<Types/>"),
             ("word/document.xml", b"\0" * (60 * 1024 * 1024))],
            ".docx")
        senses = Senses()
        senses._reader = mock.Mock()
        out = senses.read_document(bomb)
        senses._reader.read.assert_not_called()
        self.assertTrue(out["refused"])
        self.assertIn("zip_bomb_shape_do_not_extract",
                      out["refusal_issues"])

    def test_success_carries_facts_and_senses_ran(self):
        class R:
            markdown = "# Invoice\n\nTotal: 4,900 DZD\n"
            title = "Invoice"

        class Fake:
            def convert_local(self, path):
                return R()
        f = tempfile.NamedTemporaryFile(suffix=".html", delete=False,
                                        mode="w")
        f.write("<h1>Invoice</h1>")
        f.close()
        senses = Senses()
        senses._reader = MarkItDownReader(converter_factory=Fake)
        out = senses.read_document(f.name)
        self.assertIn("4,900 DZD", out["markdown"])
        self.assertEqual(out["senses_ran"], ["markitdown"])
        self.assertTrue(out["document"]["parse_ready"])


if __name__ == "__main__":
    unittest.main()
