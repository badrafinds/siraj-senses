"""Per-claim vacuity: a missing sense caps only claims it could
have contradicted, with its vacuity vector named."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.fusion import _claim_vacuity
from siraj_senses.tools import dispatch


def ev(modality, label, conf, **kw):
    return SenseEvent(modality, label, conf, **kw)


def seen():
    return [ev(Modality.VISION, "invoice", 0.9, bbox=(0, 0, 1, 1)),
            ev(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8))]


EXPECTED = {"vision": 0.4, "ocr": 0.4, "speech": 0.2}


class PerClaimVacuity(unittest.TestCase):
    def test_off_is_session_global_exactly(self):
        out = fuse(seen(), expected_modalities=EXPECTED)
        claim = out["corroboration"][0]
        self.assertEqual(claim["score"], 0.8)
        self.assertNotIn("vacuity", claim)
        self.assertFalse(out["missing_senses"]["per_claim_vacuity"])

    def test_irrelevant_missing_sense_caps_nothing(self):
        # text_on_object never needed ears: speech absent is
        # vacuous for it, so no cap despite session ignorance 0.2.
        out = fuse(seen(), expected_modalities=EXPECTED,
                   per_claim_vacuity=True)
        claim = out["corroboration"][0]
        self.assertEqual(claim["kind"], "text_on_object")
        self.assertEqual(claim["score"], 0.98)
        self.assertEqual(claim["ignorance_mass"], 0.0)
        self.assertEqual(claim["session_ignorance_mass"], 0.2)
        self.assertEqual(claim["vacuity"], {})
        self.assertIsNone(claim["cap_lift_sense"])
        self.assertEqual(claim["missing_modalities"], [])

    def test_relevant_missing_caps_harder_than_session(self):
        # seen_and_heard needs ocr+speech; speech share among
        # relevant = 0.2/0.6 = 0.3333, cap 0.6667 < session 0.8.
        events = seen() + [ev(Modality.SPEECH, "s", 0.1,
                              text="Total: 4,900 DZD")]
        out = fuse(events, expected_modalities=EXPECTED,
                   per_claim_vacuity=True)
        kinds = {c["kind"]: c for c in out["corroboration"]}
        # speech below min_confidence: no seen_and_heard claim;
        # use the helper for the exact arithmetic instead.
        self.assertEqual(kinds["text_on_object"]["score"], 0.98)
        ign, rel, miss, vac, lift = _claim_vacuity(
            "seen_and_heard", EXPECTED, {"speech"})
        self.assertEqual((ign, rel, miss), (0.3333,
                                            ["ocr", "speech"],
                                            ["speech"]))
        self.assertEqual(vac, {"speech": 0.3333})
        self.assertEqual(lift, "speech")

    def test_numeric_claim_capped_by_missing_speech(self):
        events = [ev(Modality.OCR, "t", 0.9, text="Total: 4900",
                     source="ocr-a"),
                  ev(Modality.TEXT, "d", 0.9, text="Total: 4900",
                     source="doc-a")]
        out = fuse(events, expected_modalities={
            "ocr": 0.4, "text": 0.4, "speech": 0.2},
            per_claim_vacuity=True)
        claim = out["corroboration"][0]
        self.assertEqual(claim["kind"], "numeric_slot_agreement")
        # relevant total 1.0, missing speech share 0.2.
        self.assertEqual(claim["ignorance_mass"], 0.2)
        self.assertEqual(claim["vacuity"], {"speech": 0.2})
        self.assertEqual(claim["cap_lift_sense"], "speech")
        self.assertLessEqual(claim["score"], 0.8)

    def test_cap_lift_names_biggest_missing_share(self):
        ign, _, miss, vac, lift = _claim_vacuity(
            "text_in_document",
            {"ocr": 0.1, "speech": 0.6, "text": 0.3},
            {"ocr", "speech"})
        self.assertEqual(miss, ["ocr", "speech"])
        self.assertEqual(lift, "speech")
        self.assertEqual(ign, 0.7)

    def test_unknown_kind_never_free_pass(self):
        ign, rel, miss, vac, lift = _claim_vacuity(
            "some_future_claim", EXPECTED, {"speech"})
        self.assertEqual(ign, 0.2)  # session share, conservative
        self.assertEqual(sorted(rel), ["ocr", "speech", "vision"])

    def test_no_relevant_declared_no_cap(self):
        out = fuse(seen(), expected_modalities={"speech": 1.0},
                   per_claim_vacuity=True)
        claim = out["corroboration"][0]
        self.assertEqual(claim["score"], 0.98)
        self.assertEqual(claim["relevant_modalities"], [])

    def test_requires_expected_and_bool(self):
        with self.assertRaises(ValueError):
            fuse(seen(), per_claim_vacuity=True)
        with self.assertRaises(ValueError):
            fuse(seen(), expected_modalities=EXPECTED,
                 per_claim_vacuity="yes")

    def test_tool_wiring(self):
        out = dispatch("senses_fuse", {
            "events": [e.to_dict() for e in seen()],
            "expected_modalities": EXPECTED,
            "per_claim_vacuity": True})
        self.assertEqual(out["corroboration"][0]["score"], 0.98)
        self.assertEqual(out["corroboration"][0]["vacuity"], {})
        bad = dispatch("senses_fuse", {
            "events": [], "per_claim_vacuity": True})
        self.assertEqual(bad["error"], "bad_expected_modalities")


if __name__ == "__main__":
    unittest.main()
