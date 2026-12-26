"""Corroboration: independent senses agreeing beats one sense alone,
the same sense repeated never inflates a claim."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.fusion import corroboration_score


def ev(modality, label, conf, **kw):
    return SenseEvent(modality, label, conf, **kw)


class CorroborationScore(unittest.TestCase):
    def test_single_sense_scores_its_own_confidence(self):
        score, mods = corroboration_score([(ev(Modality.OCR, "t", 0.8), 1.0)])
        self.assertEqual(score, 0.8)
        self.assertEqual(mods, ["ocr"])

    def test_independent_senses_combine_above_each_alone(self):
        score, mods = corroboration_score([
            (ev(Modality.OCR, "t", 0.8), 1.0),
            (ev(Modality.VISION, "invoice", 0.9), 1.0)])
        self.assertEqual(score, round(1 - 0.2 * 0.1, 4))  # 0.98
        self.assertEqual(mods, ["ocr", "vision"])

    def test_same_sense_repeated_never_inflates(self):
        score, mods = corroboration_score([
            (ev(Modality.OCR, "t", 0.8), 1.0),
            (ev(Modality.OCR, "t", 0.8), 1.0),
            (ev(Modality.OCR, "t", 0.6), 1.0)])
        self.assertEqual(score, 0.8)
        self.assertEqual(mods, ["ocr"])

    def test_partial_link_weight_discounts(self):
        score, _ = corroboration_score([
            (ev(Modality.OCR, "t", 1.0), 1.0),
            (ev(Modality.VISION, "invoice", 1.0), 0.5)])
        self.assertEqual(score, 1.0)  # OCR alone is already certain
        score, _ = corroboration_score([
            (ev(Modality.OCR, "t", 0.5), 1.0),
            (ev(Modality.VISION, "invoice", 1.0), 0.5)])
        self.assertEqual(score, 0.75)


class CorroborationInFuse(unittest.TestCase):
    def test_text_on_object_claim(self):
        out = fuse([
            ev(Modality.VISION, "invoice", 0.9, bbox=(0, 0, 1, 1)),
            ev(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8))])
        claims = out["corroboration"]
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["kind"], "text_on_object")
        self.assertEqual(claims[0]["score"], 0.98)
        self.assertEqual(claims[0]["independent_senses"], 2)
        self.assertEqual(out["summary"]["corroborated_claims"], 1)
        self.assertEqual(out["summary"]["strongest_claim"], 0.98)

    def test_speech_is_voice_claim(self):
        out = fuse([
            ev(Modality.VOICE_ACTIVITY, "voice", 0.9, start=0.0, end=2.5),
            ev(Modality.SPEECH, "speech", 0.8, text="hello there",
               start=0.1, end=2.4)])
        kinds = [c["kind"] for c in out["corroboration"]]
        self.assertEqual(kinds, ["speech_is_voice"])
        self.assertEqual(out["corroboration"][0]["score"], 0.98)

    def test_unconfirmed_speech_makes_no_claim(self):
        out = fuse([
            ev(Modality.VOICE_ACTIVITY, "voice", 0.9, start=5.0, end=6.0),
            ev(Modality.SPEECH, "speech", 0.8, text="hello there",
               start=0.1, end=2.4)])
        self.assertEqual(out["corroboration"], [])
        self.assertIsNone(out["summary"]["strongest_claim"])

    def test_seen_and_heard_and_in_document(self):
        out = fuse([
            ev(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8)),
            ev(Modality.SPEECH, "speech", 0.7, text="total: 4,900 dzd",
               start=0.0, end=1.0),
            ev(Modality.TEXT, "invoice.pdf", 1.0,
               text="Invoice. Total: 4,900 DZD. Thank you.")])
        kinds = {c["kind"] for c in out["corroboration"]}
        self.assertIn("seen_and_heard", kinds)
        self.assertIn("text_in_document", kinds)
        scores = [c["score"] for c in out["corroboration"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_no_agreement_no_claims(self):
        out = fuse([ev(Modality.VISION, "cat", 0.9, bbox=(0, 0, 0.5, 0.5))])
        self.assertEqual(out["corroboration"], [])
        self.assertEqual(out["summary"]["corroborated_claims"], 0)


if __name__ == "__main__":
    unittest.main()
