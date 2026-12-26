"""Live trust guard: routing + conflicts + loop veto per utterance."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import guard_transcript, repetition_report, dispatch
from siraj_senses.events import SenseEvent, Modality
from siraj_senses.streaming import SpeechSegment

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def segment(start=1.0, end=3.0):
    return SpeechSegment(start=start, end=end, pcm=b"\x00\x00" * 16000,
                         sample_rate=16000, peak_rms=0.5)


def speech(text, conf=0.95, start=1.1, end=2.9):
    return SenseEvent(Modality.SPEECH, "speech", conf, text=text,
                      start=start, end=end, source="fake-for-test")


class RepetitionTests(unittest.TestCase):
    def test_looped_phrase_flags(self):
        r = repetition_report("thanks for watching " * 8)
        self.assertTrue(r["loop"])
        self.assertGreater(r["loop_strength"], 0.5)
        self.assertEqual(r["worst_trigram"], "thanks for watching")

    def test_natural_repetition_and_short_text_never_flag(self):
        self.assertFalse(repetition_report("very very very good")["loop"])
        self.assertFalse(repetition_report(
            "the total is fifty and the tax is five today please")["loop"])
        self.assertFalse(repetition_report("")["loop"])
        self.assertIsNone(repetition_report("")["unique_ratio"])


class GuardTests(unittest.TestCase):
    def test_clean_utterance_accepts_live(self):
        g = guard_transcript(segment(),
                             [speech("read the total please now")])
        self.assertEqual(g["decision"], "accept")
        self.assertEqual(g["transcript"], "read the total please now")

    def test_loop_vetoes_even_when_vad_agrees(self):
        # The invented case: hallucinated loop over real noise --
        # VAD corroborates, routing alone would accept, guard must not.
        g = guard_transcript(segment(), [speech("thanks for watching " * 8)])
        self.assertEqual(g["decision"], "verify")
        self.assertEqual(g["conflicts"][0]["kind"], "repetition_loop")
        self.assertTrue(any(r["decision"] == "accept"
                            for r in g["routing"]))

    def test_speech_outside_voice_window_verifies(self):
        g = guard_transcript(segment(), [speech(
            "words from nowhere at all", start=9.0, end=10.0)])
        self.assertEqual(g["decision"], "verify")
        self.assertIn("speech_without_voice",
                      [c["kind"] for c in g["conflicts"]])

    def test_empty_transcript_over_voice_verifies(self):
        g = guard_transcript(segment(), [])
        self.assertEqual(g["decision"], "verify")
        self.assertIn("no transcript", g["reasons"][0])

    def test_stakes_raise_the_bar_live(self):
        ev = [speech("transfer the money today please", conf=0.8)]
        self.assertEqual(guard_transcript(segment(), ev, "low")["decision"],
                         "accept")
        self.assertEqual(
            guard_transcript(segment(), ev, "critical")["decision"],
            "verify")

    def test_weak_claim_abstains_and_bad_stakes_raises(self):
        g = guard_transcript(segment(),
                             [speech("mumble mumble words here", conf=0.3)])
        self.assertEqual(g["decision"], "abstain")
        with self.assertRaises(ValueError):
            guard_transcript(segment(), [speech("hello there friend")],
                             stakes="everything")

    def test_tool_bad_stakes_is_error_data(self):
        out = dispatch("senses_stream_listen",
                       {"audio_path": str(FIXTURES / "tone.wav"),
                        "stakes": "everything"})
        self.assertEqual(out["error"], "bad_stakes")


if __name__ == "__main__":
    unittest.main()
