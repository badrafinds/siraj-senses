"""Spoken number words in numeric slots: ASR writes "fifty", OCR
writes "15" -- same slot machinery, grouping ambiguity kept as
candidates, digit strings are identifiers, fifteen/fifty named."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.conflicts import (extract_numeric_slots,
                                    spoken_number_candidates)


def ev(modality, conf, **kw):
    return SenseEvent(modality, "x", conf, **kw)


class Grammar(unittest.TestCase):
    def test_cardinals(self):
        self.assertEqual(spoken_number_candidates("fifty"), (50.0,))
        self.assertEqual(spoken_number_candidates("forty-seven"),
                         (47.0,))
        self.assertEqual(spoken_number_candidates("fifteen hundred"),
                         (1500.0,))
        self.assertEqual(spoken_number_candidates(
            "one thousand two hundred and thirty four"), (1234.0,))
        self.assertEqual(spoken_number_candidates("a hundred"),
                         (100.0,))
        self.assertEqual(spoken_number_candidates(
            "twenty five point five"), (25.5,))
        self.assertEqual(spoken_number_candidates("minus fifty"),
                         (-50.0,))

    def test_grouping_ambiguity_keeps_candidates(self):
        self.assertEqual(spoken_number_candidates("one fifty"),
                         (1.5, 150.0))

    def test_digit_string_is_not_a_value(self):
        self.assertEqual(spoken_number_candidates("five five"), ())
        self.assertEqual(
            extract_numeric_slots("total five five five"), [])

    def test_ordinals_and_bare_hundred_refused(self):
        self.assertEqual(spoken_number_candidates("first"), ())
        self.assertEqual(spoken_number_candidates("hundred"), ())


class Slots(unittest.TestCase):
    def test_labelled_spoken_with_unit(self):
        slots = extract_numeric_slots("the total is fifty dollars")
        self.assertEqual(slots[0]["slot"], "total")
        self.assertEqual(slots[0]["candidates"], [50.0])
        self.assertEqual(slots[0]["unit"], "usd")
        self.assertTrue(slots[0]["spoken"])

    def test_label_after_value(self):
        slots = extract_numeric_slots("fifty dollars total")
        self.assertEqual(slots[0]["slot"], "total")

    def test_money_cents_tail(self):
        for text in ("total forty seven dollars fifty",
                     "total forty seven dollars and fifty cents"):
            slots = extract_numeric_slots(text)
            self.assertEqual(slots[0]["candidates"], [47.5], text)

    def test_identifier_slot_skipped(self):
        self.assertEqual(extract_numeric_slots("invoice fifty"), [])

    def test_unlabelled_spoken_skipped(self):
        self.assertEqual(extract_numeric_slots("fifty"), [])


class Conflicts(unittest.TestCase):
    def test_teen_tens_confusion_named(self):
        out = fuse([ev(Modality.OCR, 0.95, text="Total 15"),
                    ev(Modality.SPEECH, 0.9,
                       text="the total is fifty dollars")])
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertEqual(out["conflicts"][0]["likely_cause"],
                         "teen_tens_confusion_suspect")

    def test_spoken_agrees_with_digits(self):
        out = fuse([ev(Modality.OCR, 0.95, text="Total 50"),
                    ev(Modality.SPEECH, 0.9,
                       text="the total is fifty dollars")])
        self.assertEqual(out["conflicts"], [])

    def test_ambiguous_grouping_agrees_both_ways(self):
        for seen in ("Total 150", "Total 1.50"):
            out = fuse([ev(Modality.OCR, 0.95, text=seen),
                        ev(Modality.SPEECH, 0.9,
                           text="total one fifty")])
            self.assertEqual(out["conflicts"], [], seen)

    def test_money_tail_agrees(self):
        out = fuse([ev(Modality.OCR, 0.95, text="Total 47.50"),
                    ev(Modality.SPEECH, 0.9,
                       text="total forty seven dollars fifty")])
        self.assertEqual(out["conflicts"], [])


if __name__ == "__main__":
    unittest.main()
