import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, dispatch, fuse
from siraj_senses.readback import (digit_words, parse_readback_reply,
                                   plan_readback)


def claim(rows, stakes="normal"):
    out = fuse([SenseEvent(m, "x", 0.95, text=t, source=s)
                for s, m, t in rows], stakes=stakes)
    return next(c for c in out["corroboration"]
                if c["kind"] == "numeric_slot_agreement")


class DigitWords(unittest.TestCase):
    def test_digits_one_word_each(self):
        self.assertEqual(digit_words(50), "five zero")
        self.assertEqual(digit_words("1.50"), "one point five zero")
        self.assertEqual(digit_words(-15), "minus one five")
        self.assertEqual(digit_words(1000), "one zero zero zero")

    def test_refuses_non_readings(self):
        for bad in (True, float("nan"), float("inf"), "1,234",
                    "fifty", None, 1e20):
            with self.assertRaises(ValueError):
                digit_words(bad)


class Plan(unittest.TestCase):
    def test_exact_agreement_normal_stakes_implicit(self):
        c = claim([("ocr", Modality.OCR, "Total 50"),
                   ("asr", Modality.SPEECH, "total fifty")])
        plan = plan_readback(c)
        self.assertEqual(plan["mode"], "implicit")
        self.assertIsNone(plan["prompt"])

    def test_high_stakes_forces_explicit_digit_prompt(self):
        c = claim([("ocr", Modality.OCR, "Total 50"),
                   ("asr", Modality.SPEECH, "total fifty")])
        plan = plan_readback(c, stakes="high")
        self.assertEqual(plan["mode"], "explicit")
        self.assertIn("five zero", plan["prompt"])
        self.assertNotIn("fifty", plan["prompt"])
        self.assertNotIn("right?", plan["prompt"])  # no yes-bias

    def test_shared_ambiguity_offers_both_readings_as_digits(self):
        c = claim([("ocr", Modality.OCR, "Total 1,234"),
                   ("doc", Modality.TEXT, "Total 1,234")])
        plan = plan_readback(c)
        self.assertEqual(plan["mode"], "explicit")
        self.assertIn("ambiguous_readings", plan["reasons"])
        self.assertIn("one two three four", plan["prompt"])
        self.assertIn("one point two three four", plan["prompt"])

    def test_teen_tens_conflict_plans_readback(self):
        out = fuse([SenseEvent(Modality.OCR, "x", 0.95,
                               text="Total 15", source="ocr"),
                    SenseEvent(Modality.SPEECH, "x", 0.95,
                               text="total fifty", source="asr")])
        conflict = next(c for c in out["conflicts"]
                        if c.get("likely_cause") ==
                        "teen_tens_confusion_suspect")
        plan = plan_readback(conflict)
        self.assertIn("teen_tens_confusion_suspect",
                      plan["reasons"])

    def test_bad_stakes_and_empty_claim_raise(self):
        with self.assertRaises(ValueError):
            plan_readback({"value": 5}, stakes="urgent")
        with self.assertRaises(ValueError):
            plan_readback({"slot": "total"})


class Reply(unittest.TestCase):
    def setUp(self):
        c = claim([("ocr", Modality.OCR, "Total 50"),
                   ("asr", Modality.SPEECH, "total fifty")])
        self.plan = plan_readback(c, stakes="critical")

    def test_digit_reply_confirms(self):
        for reply in ("five zero", "50", "five oh"):
            out = parse_readback_reply(self.plan, reply)
            self.assertEqual(out["verdict"], "confirmed", reply)
            self.assertEqual(out["value"], "50")
            self.assertEqual(out["journal_outcome"], "verified")

    def test_yes_roger_and_bare_cardinal_confirm_nothing(self):
        for reply in ("yes", "roger", "correct", "fifty", ""):
            out = parse_readback_reply(self.plan, reply)
            self.assertEqual(out["verdict"], "inconclusive", reply)
            self.assertIsNone(out["journal_outcome"])

    def test_correction_is_full_value_and_refutes(self):
        out = parse_readback_reply(self.plan, "one five")
        self.assertEqual(out["verdict"], "corrected")
        self.assertEqual(out["value"], "15")
        self.assertEqual(out["journal_outcome"], "refuted")

    def test_trailing_zero_value_confirmed_numerically(self):
        plan = plan_readback({"slot": "total", "value": "1.50",
                              "ambiguous": True,
                              "readings": ["1.50", "150"]})
        out = parse_readback_reply(plan, "one point five")
        self.assertEqual(out["verdict"], "confirmed")
        self.assertEqual(out["value"], "1.50")


class Tool(unittest.TestCase):
    def test_dispatch_plan_and_reply(self):
        out = dispatch("senses_readback",
                       {"claim": {"slot": "total", "value": 50},
                        "stakes": "high"})
        self.assertEqual(out["mode"], "explicit")
        out = dispatch("senses_readback",
                       {"plan": out, "reply": "yes"})
        self.assertEqual(out["verdict"], "inconclusive")

    def test_dispatch_bad_input_is_error_data(self):
        out = dispatch("senses_readback",
                       {"claim": {"value": 5}, "stakes": "urgent"})
        self.assertEqual(out["error"], "bad_readback")


if __name__ == "__main__":
    unittest.main()
