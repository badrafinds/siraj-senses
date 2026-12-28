"""Check digits + read-back outcomes auto-journaled (run #12).

Checksum eliminates, never confirms; a confirmed reading credits
its source and refutes only losing-only sources (candidate-set
ambiguity from one sense is not an error); inconclusive records
nothing.
"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, apply_readback,
                          checksum_tiebreak, dispatch,
                          identifier_check, plan_readback,
                          tool_schemas)


class TestIdentifierCheck(unittest.TestCase):
    def test_known_valid_each_scheme(self):
        cases = [("79927398713", "luhn"),
                 ("4006381333931", "gs1"),
                 ("0306406152", "isbn10"),
                 ("978-3-16-148410-0", "isbn13"),
                 ("GB29 NWBK 6016 1331 9268 19", "iban")]
        for value, scheme in cases:
            out = identifier_check(value, scheme)
            self.assertTrue(out["valid"], (value, scheme))
            self.assertTrue(out["well_formed_only"])

    def test_single_digit_error_fails_every_scheme(self):
        cases = [("79927398714", "luhn"),
                 ("4006381333932", "gs1"),
                 ("0306406153", "isbn10"),
                 ("9783161484101", "isbn13"),
                 ("GB29NWBK60161331926818", "iban")]
        for value, scheme in cases:
            self.assertFalse(identifier_check(value, scheme)["valid"],
                             (value, scheme))

    def test_luhn_blind_spot_named_not_hidden(self):
        out = identifier_check("79927398713", "luhn")
        self.assertIn("09<->90", out["catches"])
        self.assertIn("1 in 10", out["false_pass"])
        iban = identifier_check("GB29NWBK60161331926819", "iban")
        self.assertIn("1 in 97", iban["false_pass"])
        self.assertEqual(iban["unchecked"],
                         ["country_specific_length"])

    def test_malformed_raises_not_false(self):
        for value, scheme in [("123", "luhn"), ("97831614841A0",
                              "isbn13"), ("GB29", "iban"),
                              ("0306406152", "nope")]:
            with self.assertRaises(ValueError):
                identifier_check(value, scheme)

    def test_tiebreak_eliminates_never_confirms(self):
        out = checksum_tiebreak(
            ["9783161484100", "9783161484101", "97831614841"],
            "isbn13")
        self.assertEqual(out["survivors"], ["9783161484100"])
        self.assertEqual(out["eliminated"], ["9783161484101"])
        self.assertEqual(len(out["malformed"]), 1)
        self.assertTrue(out["decisive"])
        self.assertFalse(out["confirmed"])

    def test_tiebreak_all_pass_or_all_fail_not_decisive(self):
        both = checksum_tiebreak(
            ["9783161484100", "9780132350884"], "isbn13")
        self.assertFalse(both["decisive"])
        none = checksum_tiebreak(["9783161484101"], "isbn13")
        self.assertEqual(none["survivors"], [])
        self.assertFalse(none["decisive"])
        with self.assertRaises(ValueError):
            checksum_tiebreak([], "isbn13")


def _plan():
    return plan_readback(
        {"slot": "total", "value": None,
         "readings": ["15", "50"],
         "likely_cause": "teen_tens_confusion_suspect"},
        stakes="high")


class TestApplyReadback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.journal = EventJournal(
            str(pathlib.Path(self.tmp.name) / "j.db"))

    def tearDown(self):
        self.journal.close()
        self.tmp.cleanup()

    def test_confirmed_credits_winner_refutes_loser(self):
        out = apply_readback(self.journal, _plan(), "one five",
                             {"15": "ocr", "50": "asr"})
        self.assertEqual(out["verdict"], "confirmed")
        outcomes = {(o["source"], o["verified"])
                    for o in self.journal.outcomes()}
        self.assertEqual(outcomes, {("ocr", True), ("asr", False)})
        self.assertEqual(len(out["recorded"]), 2)

    def test_same_source_both_sides_credited_never_debited(self):
        # One sense, candidate-set ambiguity: candidates are not
        # assertions, so confirming one must not refute the sense
        # for having kept the other reading open.
        out = apply_readback(self.journal, _plan(), "one five",
                             {"15": "ocr", "50": ["ocr", "asr"]})
        outcomes = {(o["source"], o["verified"])
                    for o in self.journal.outcomes()}
        self.assertEqual(outcomes, {("ocr", True), ("asr", False)})
        self.assertEqual(out["verdict"], "confirmed")

    def test_corrected_refutes_everyone_verifies_nobody(self):
        out = apply_readback(self.journal, _plan(), "two five",
                             {"15": "ocr", "50": "asr"})
        self.assertEqual(out["verdict"], "corrected")
        outcomes = {(o["source"], o["verified"])
                    for o in self.journal.outcomes()}
        self.assertEqual(outcomes,
                         {("ocr", False), ("asr", False)})

    def test_inconclusive_records_nothing(self):
        for reply in ("yes", "fifty", "roger"):
            out = apply_readback(self.journal, _plan(), reply,
                                 {"15": "ocr", "50": "asr"})
            self.assertEqual(out["recorded"], [])
        self.assertEqual(self.journal.outcomes(), [])

    def test_unknown_reading_key_raises(self):
        with self.assertRaises(ValueError):
            apply_readback(self.journal, _plan(), "one five",
                           {"99": "ocr"})
        self.assertEqual(self.journal.outcomes(), [])

    def test_tool_wiring_and_count(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_identifier_check", names)
        self.assertEqual(len(names), 28)
        out = dispatch("senses_identifier_check",
                       {"value": "9783161484100",
                        "scheme": "isbn13"})
        self.assertTrue(out["valid"])
        bad = dispatch("senses_identifier_check",
                       {"value": "x", "scheme": "isbn13"})
        self.assertEqual(bad["error"], "bad_identifier")
        # sources without a journal would record nowhere: named.
        orphan = dispatch("senses_readback",
                          {"plan": _plan(), "reply": "one five",
                           "sources": {"15": "ocr"}})
        self.assertEqual(orphan["error"], "bad_readback")


if __name__ == "__main__":
    unittest.main()
