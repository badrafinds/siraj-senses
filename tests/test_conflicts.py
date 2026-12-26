"""Conflict claims: confident senses disagreeing get flagged,
uncertain senses cannot sabotage, absence is never a conflict."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.conflicts import conflict_severity, find_conflicts


def ev(modality, label, conf, **kw):
    return SenseEvent(modality, label, conf, **kw)


class Severity(unittest.TestCase):
    def test_weaker_side_caps_severity(self):
        self.assertEqual(conflict_severity(0.95, 0.3), 0.3)

    def test_uncertain_sense_cannot_sabotage(self):
        self.assertLess(conflict_severity(0.99, 0.26), 0.3)

    def test_contradiction_discounts(self):
        self.assertEqual(conflict_severity(0.8, 0.9, 0.5), 0.4)


class Detectors(unittest.TestCase):
    def test_speech_without_voice_flagged(self):
        out = find_conflicts([
            ev(Modality.SPEECH, "s", 0.9, text="hello there",
               start=5.0, end=6.0),
            ev(Modality.VOICE_ACTIVITY, "v", 0.95, start=0.0, end=1.0)])
        kinds = [c["kind"] for c in out]
        self.assertIn("speech_without_voice", kinds)
        top = [c for c in out if c["kind"] == "speech_without_voice"][0]
        self.assertEqual(top["severity"], 0.9)
        self.assertEqual(top["action"], "verify_before_acting")

    def test_no_vad_run_means_no_conflict(self):
        out = find_conflicts([
            ev(Modality.SPEECH, "s", 0.9, text="hello",
               start=5.0, end=6.0)])
        self.assertEqual(out, [])

    def test_aligned_speech_and_voice_no_conflict(self):
        out = find_conflicts([
            ev(Modality.SPEECH, "s", 0.9, text="hello",
               start=0.1, end=0.9),
            ev(Modality.VOICE_ACTIVITY, "v", 0.95, start=0.0, end=1.0)])
        self.assertEqual(out, [])

    def test_seen_vs_heard_mismatch(self):
        out = find_conflicts([
            ev(Modality.OCR, "t", 0.9, text="the door is open now"),
            ev(Modality.SPEECH, "s", 0.85, text="the door is closed now")])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["kind"], "seen_vs_heard_mismatch")
        self.assertEqual(out[0]["modalities"], ["ocr", "speech"])

    def test_identical_seen_and_heard_is_not_conflict(self):
        out = find_conflicts([
            ev(Modality.OCR, "t", 0.9, text="total due now"),
            ev(Modality.SPEECH, "s", 0.85, text="total due now")])
        self.assertEqual(out, [])

    def test_unrelated_texts_not_conflict(self):
        out = find_conflicts([
            ev(Modality.OCR, "t", 0.9, text="invoice number seven"),
            ev(Modality.SPEECH, "s", 0.85, text="weather is sunny today")])
        self.assertEqual(out, [])

    def test_same_slot_label_disagreement(self):
        out = find_conflicts([
            ev(Modality.VISION, "cat", 0.92, bbox=(0.1, 0.1, 0.5, 0.5)),
            ev(Modality.VISION, "dog", 0.88, bbox=(0.1, 0.1, 0.5, 0.5))])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["kind"], "same_slot_label")
        self.assertEqual(out[0]["severity"], 0.88)

    def test_same_label_same_box_agrees(self):
        out = find_conflicts([
            ev(Modality.VISION, "cat", 0.92, bbox=(0.1, 0.1, 0.5, 0.5)),
            ev(Modality.VISION, "cat", 0.88, bbox=(0.1, 0.1, 0.5, 0.5))])
        self.assertEqual(out, [])

    def test_below_confidence_floor_ignored(self):
        out = find_conflicts([
            ev(Modality.VISION, "cat", 0.92, bbox=(0.1, 0.1, 0.5, 0.5)),
            ev(Modality.VISION, "dog", 0.1, bbox=(0.1, 0.1, 0.5, 0.5))])
        self.assertEqual(out, [])

    def test_ranked_worst_first(self):
        out = find_conflicts([
            ev(Modality.VISION, "cat", 0.6, bbox=(0.1, 0.1, 0.5, 0.5)),
            ev(Modality.VISION, "dog", 0.55, bbox=(0.1, 0.1, 0.5, 0.5)),
            ev(Modality.OCR, "a", 0.95, text="open now",
               bbox=(0.6, 0.6, 0.9, 0.8)),
            ev(Modality.OCR, "b", 0.93, text="closed now",
               bbox=(0.6, 0.6, 0.9, 0.8))])
        self.assertEqual([c["kind"] for c in out],
                         ["same_slot_text", "same_slot_label"])


class FusionIntegration(unittest.TestCase):
    def test_fuse_emits_conflicts_and_summary_count(self):
        out = fuse([
            ev(Modality.SPEECH, "s", 0.9, text="hello there",
               start=5.0, end=6.0),
            ev(Modality.VOICE_ACTIVITY, "v", 0.95, start=0.0, end=1.0)])
        self.assertTrue(out["conflicts"])
        self.assertEqual(out["summary"]["conflicts"],
                         len(out["conflicts"]))
        self.assertIsNotNone(out["summary"]["worst_conflict"])

    def test_fuse_clean_input_has_no_conflicts(self):
        out = fuse([ev(Modality.VISION, "cat", 0.9,
                       bbox=(0, 0, 0.5, 0.5))])
        self.assertEqual(out["conflicts"], [])
        self.assertIsNone(out["summary"]["worst_conflict"])


if __name__ == "__main__":
    unittest.main()
