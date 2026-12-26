"""Numeric slot conflicts: senses reading different numbers for the
same labelled slot. Parsing never guesses a separator -- ambiguous
tokens keep every candidate reading, and disagreement must survive
all of them. Identifiers and dates are not arithmetic."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.conflicts import (extract_numeric_slots,
                                    find_conflicts, number_candidates)


def ev(modality, conf, **kw):
    return SenseEvent(modality, "x", conf, **kw)


class Candidates(unittest.TestCase):
    def test_both_separator_conventions_agree(self):
        self.assertEqual(number_candidates("1,234.56"), (1234.56,))
        self.assertEqual(number_candidates("1.234,56"), (1234.56,))

    def test_single_separator_three_digits_is_ambiguous(self):
        self.assertEqual(number_candidates("1,234"), (1.234, 1234.0))
        self.assertEqual(number_candidates("1.234"), (1.234, 1234.0))

    def test_decimal_comma_and_space_thousands(self):
        self.assertEqual(number_candidates("12,50"), (12.5,))
        self.assertEqual(number_candidates("4 900"), (4900.0,))

    def test_parentheses_are_negative(self):
        self.assertEqual(number_candidates("(450.00)"), (-450.0,))

    def test_version_string_is_not_a_number(self):
        self.assertEqual(number_candidates("0.7.0"), ())


class Extraction(unittest.TestCase):
    def test_labelled_number_with_unit(self):
        slots = extract_numeric_slots("Total 4,900 DZD")
        self.assertEqual(slots[0]["slot"], "total")
        self.assertEqual(slots[0]["unit"], "dzd")

    def test_identifiers_and_dates_skipped(self):
        slots = extract_numeric_slots(
            "Invoice 00081 on 2026-12-26, total 50")
        self.assertEqual([s["slot"] for s in slots], ["total"])

    def test_bare_number_has_no_slot(self):
        self.assertEqual(extract_numeric_slots("50"), [])


class Conflicts(unittest.TestCase):
    def test_decimal_shift_flagged_with_cause(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="Total 4,900 DZD"),
            ev(Modality.TEXT, 0.9, text="Total 490 DZD")])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["kind"], "numeric_slot_mismatch")
        self.assertEqual(out[0]["likely_cause"],
                         "decimal_shift_suspect")
        self.assertEqual(out[0]["action"], "verify_before_acting")

    def test_ambiguous_separator_never_false_conflicts(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="Total 1,234"),
            ev(Modality.TEXT, 0.9, text="Total 1234")])
        self.assertEqual(out, [])

    def test_separator_conventions_agree_across_senses(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="Total 1.234,56"),
            ev(Modality.TEXT, 0.9, text="Total 1,234.56")])
        self.assertEqual(out, [])

    def test_seen_vs_heard_number_named_precisely(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.9, text="total due 50 dollars"),
            ev(Modality.SPEECH, 0.85, text="total due 15 dollars")])
        self.assertEqual([c["kind"] for c in out],
                         ["numeric_slot_mismatch"])

    def test_different_slots_do_not_conflict(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="Subtotal 100"),
            ev(Modality.TEXT, 0.9, text="Total 120")])
        self.assertEqual(out, [])

    def test_different_units_are_conversion_not_conflict(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="weight 50 kg"),
            ev(Modality.TEXT, 0.9, text="weight 50 g")])
        self.assertEqual(out, [])

    def test_sign_flip_and_transposition_causes(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="balance (450.00)"),
            ev(Modality.TEXT, 0.9, text="balance 450.00")])
        self.assertEqual(out[0]["likely_cause"], "sign_flip_suspect")
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="total 123"),
            ev(Modality.TEXT, 0.9, text="total 132")])
        self.assertEqual(out[0]["likely_cause"],
                         "digit_transposition_suspect")

    def test_glyph_confusion_suspect(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.95, text="total 86"),
            ev(Modality.TEXT, 0.9, text="total 66")])
        self.assertEqual(out[0]["likely_cause"],
                         "glyph_confusion_suspect")

    def test_uncertain_sense_cannot_sabotage(self):
        out = find_conflicts([
            ev(Modality.OCR, 0.99, text="Total 4900"),
            ev(Modality.TEXT, 0.26, text="Total 490")])
        self.assertLess(out[0]["severity"], 0.3)

    def test_fuse_surfaces_numeric_conflict(self):
        out = fuse([
            ev(Modality.OCR, 0.95, text="Total 4,900 DZD"),
            ev(Modality.TEXT, 0.9, text="Total 490 DZD")])
        self.assertEqual(out["summary"]["conflicts"], 1)
        self.assertEqual(out["conflicts"][0]["slot"], "total")


if __name__ == "__main__":
    unittest.main()
