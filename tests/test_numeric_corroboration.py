"""Numeric slot agreement: corroboration's mirror completed.

Agreement used to mean only "no conflict", which routing cannot act
on. Now independent senses agreeing on a labelled slot emit a
routable claim -- but shared ambiguity is not agreement, correlated
witnesses earn nothing, and near agreement pins no exact value."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse


def ev(modality, conf, text, source):
    return SenseEvent(modality, "x", conf, text=text, source=source)


def numeric(out):
    return [c for c in out["corroboration"]
            if c["kind"] == "numeric_slot_agreement"]


class NumericAgreement(unittest.TestCase):
    def test_seen_and_spoken_agree_accepts(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 50", "ocr"),
                    ev(Modality.SPEECH, 0.9,
                       "the total is fifty dollars", "asr")])
        (claim,) = numeric(out)
        self.assertEqual((claim["slot"], claim["value"],
                          claim["unit"]), ("total", 50, "usd"))
        self.assertTrue(claim["exact"])
        self.assertFalse(claim["ambiguous"])
        self.assertEqual(out["routing"][0]["decision"], "accept")

    def test_eu_us_formats_agree_exactly(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 1.234,56", "ocr"),
                    ev(Modality.TEXT, 0.95, "Total 1,234.56", "doc")])
        (claim,) = numeric(out)
        self.assertEqual(claim["value"], 1234.56)
        self.assertTrue(claim["exact"])

    def test_shared_ambiguity_verifies_and_claims_no_value(self):
        # Both senses unsure between 1234 and 1.234: overlapping
        # candidate sets are not agreement on a value.
        out = fuse([ev(Modality.OCR, 0.95, "Total 1,234", "ocr"),
                    ev(Modality.TEXT, 0.95, "Total 1,234", "doc")])
        (claim,) = numeric(out)
        self.assertIsNone(claim["value"])
        self.assertEqual(claim["readings"], [1.234, 1234])
        self.assertTrue(claim["ambiguous"])
        self.assertEqual(out["routing"][0]["decision"], "verify")

    def test_one_sided_ambiguity_discounted_not_hidden(self):
        exact = fuse([ev(Modality.OCR, 0.95, "Total 150", "ocr"),
                      ev(Modality.SPEECH, 0.9,
                         "total one hundred fifty", "asr")])
        ambig = fuse([ev(Modality.OCR, 0.95, "Total 150", "ocr"),
                      ev(Modality.SPEECH, 0.9,
                         "total one fifty", "asr")])
        self.assertLess(numeric(ambig)[0]["score"],
                        numeric(exact)[0]["score"])
        claim = numeric(ambig)[0]
        self.assertEqual(claim["value"], 150)  # OCR pins it
        self.assertEqual(claim["alternatives"], [1.5])

    def test_same_source_two_modalities_is_one_witness(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 50", "vlm"),
                    ev(Modality.SPEECH, 0.9, "total fifty", "vlm")])
        self.assertEqual(numeric(out), [])

    def test_same_modality_two_sources_no_claim(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 50", "ocr1"),
                    ev(Modality.OCR, 0.95, "Total 50", "ocr2")])
        self.assertEqual(numeric(out), [])

    def test_single_sense_and_repeat_no_claim(self):
        out = fuse([ev(Modality.OCR, 0.95,
                       "Total 50 total 50", "ocr")])
        self.assertEqual(numeric(out), [])

    def test_unit_mismatch_no_claim(self):
        out = fuse([ev(Modality.OCR, 0.95, "weight 50 kg", "ocr"),
                    ev(Modality.SPEECH, 0.9, "weight fifty g", "asr")])
        self.assertEqual(numeric(out), [])

    def test_third_sense_conflict_blocks_acceptance(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 50", "ocr"),
                    ev(Modality.SPEECH, 0.9, "total fifty", "asr"),
                    ev(Modality.TEXT, 0.95, "Total 15", "doc")])
        self.assertEqual(len(numeric(out)), 1)
        self.assertTrue(out["conflicts"])
        self.assertEqual(out["routing"][0]["decision"], "verify")

    def test_near_agreement_claims_range_and_verifies(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 1000", "ocr"),
                    ev(Modality.TEXT, 0.95, "Total 1001", "doc")])
        (claim,) = numeric(out)
        self.assertIsNone(claim["value"])
        self.assertEqual(claim["value_range"], [1000, 1001])
        self.assertFalse(claim["exact"])
        self.assertEqual(out["routing"][0]["decision"], "verify")
        self.assertEqual(out["conflicts"], [])

    def test_two_slots_two_claims(self):
        out = fuse([ev(Modality.OCR, 0.95, "Total 50 tax 5", "ocr"),
                    ev(Modality.SPEECH, 0.9,
                       "total fifty tax five", "asr")])
        self.assertEqual({c["slot"] for c in numeric(out)},
                         {"total", "tax"})

    def test_qty_synonym_agrees_with_quantity(self):
        out = fuse([ev(Modality.OCR, 0.95, "qty 12", "ocr"),
                    ev(Modality.SPEECH, 0.9,
                       "quantity twelve", "asr")])
        (claim,) = numeric(out)
        self.assertEqual((claim["slot"], claim["value"]),
                         ("quantity", 12))

    def test_identifier_slot_never_claims(self):
        out = fuse([ev(Modality.OCR, 0.95, "invoice 12345", "ocr"),
                    ev(Modality.TEXT, 0.95, "invoice 12345", "doc")])
        self.assertEqual(numeric(out), [])

    def test_credibility_discount_lowers_score(self):
        events = [ev(Modality.OCR, 0.95, "Total 50", "ocr"),
                  ev(Modality.SPEECH, 0.9, "total fifty", "asr")]
        plain = numeric(fuse(events))[0]["score"]
        muted = numeric(fuse(events,
                             credibility={"ocr": 0.4}))[0]["score"]
        self.assertLess(muted, plain)

    def test_low_confidence_agreement_abstains_or_verifies(self):
        out = fuse([ev(Modality.OCR, 0.3, "Total 50", "ocr"),
                    ev(Modality.SPEECH, 0.3, "total fifty", "asr")],
                   stakes="critical")
        self.assertEqual(len(numeric(out)), 1)
        self.assertNotEqual(out["routing"][0]["decision"], "accept")


if __name__ == "__main__":
    unittest.main()
