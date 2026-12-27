"""Identifier slots in fusion: label-anchored, checksum as third
channel. Agreement on a well-formed identifier claims; agreement
on an impossible one conflicts; disagreement eliminates, never
confirms; well-formed rivals cannot be decided by checksum."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (Modality, SenseEvent, fuse,
                          extract_identifier_slots)

ISBN = "9780306406157"
ISBN_BAD = "9780306406158"  # last digit misread: checksum fails
ISBN_RIVAL = "9791090636071"  # also well-formed
SPOKEN = ("isbn nine seven eight zero three zero six four zero "
          "six one five seven")


def run(rows, stakes="normal"):
    return fuse([SenseEvent(mod, "x", conf, text=text, source=src)
                 for src, mod, text, conf in rows], stakes=stakes)


def kinds(out, key):
    return [c["kind"] for c in out[key]]


class Extraction(unittest.TestCase):
    def test_label_anchors_scheme_shape_alone_does_not(self):
        self.assertEqual(extract_identifier_slots(ISBN), [])
        obs = extract_identifier_slots(f"ISBN {ISBN}")[0]
        self.assertEqual((obs["scheme"], obs["valid"]),
                         ("isbn13", True))

    def test_hyphenated_and_grouped_forms(self):
        obs = extract_identifier_slots("ISBN 978-0-306-40615-7")[0]
        self.assertEqual(obs["value"], ISBN)
        obs = extract_identifier_slots(
            "IBAN DE89 3704 0044 0532 0130 00")[0]
        self.assertTrue(obs["valid"])
        self.assertEqual(obs["unchecked"],
                         ["country_specific_length"])

    def test_spoken_digit_by_digit_lands_in_same_slot(self):
        obs = extract_identifier_slots(SPOKEN)[0]
        self.assertEqual((obs["slot"], obs["value"], obs["valid"]),
                         ("isbn", ISBN, True))

    def test_bookland_prefix_is_second_channel(self):
        # 1234567890128 passes the GS1 checksum but is no ISBN-13.
        obs = extract_identifier_slots("ISBN 1234567890128")[0]
        self.assertTrue(obs["checksum_valid"])
        self.assertFalse(obs["prefix_ok"])
        self.assertFalse(obs["valid"])

    def test_following_number_is_not_swallowed(self):
        obs = extract_identifier_slots(
            "ISBN 978 0 306 40615 7 total 50")[0]
        self.assertEqual(obs["value"], ISBN)

    def test_meta_slot_anchors_bare_identifier(self):
        obs = extract_identifier_slots(ISBN, "isbn")[0]
        self.assertTrue(obs["valid"])


class Fusion(unittest.TestCase):
    def test_independent_agreement_claims_and_accepts(self):
        out = run([("ocr", Modality.OCR, f"ISBN {ISBN}", 0.95),
                   ("asr", Modality.SPEECH, SPOKEN, 0.95)])
        claim = next(c for c in out["corroboration"]
                     if c["kind"] == "identifier_slot_agreement")
        self.assertEqual(claim["value"], ISBN)
        self.assertTrue(claim["well_formed_only"])
        self.assertFalse(claim["confirmed"])
        route = next(r for r in out["routing"]
                     if r["kind"] == "identifier_slot_agreement")
        self.assertEqual(route["decision"], "accept")

    def test_same_source_agreement_earns_nothing(self):
        out = run([("vlm", Modality.OCR, f"ISBN {ISBN}", 0.95),
                   ("vlm", Modality.SPEECH, SPOKEN, 0.95)])
        self.assertNotIn("identifier_slot_agreement",
                         kinds(out, "corroboration"))

    def test_agreement_on_impossible_identifier_conflicts(self):
        out = run([("ocr", Modality.OCR, f"ISBN {ISBN_BAD}", 0.95),
                   ("doc", Modality.TEXT, f"ISBN {ISBN_BAD}", 0.95)])
        self.assertNotIn("identifier_slot_agreement",
                         kinds(out, "corroboration"))
        conflict = next(c for c in out["conflicts"]
                        if c["kind"] == "identifier_checksum_failure")
        self.assertIn("fails its own isbn13 checksum",
                      conflict["claim"])
        self.assertTrue(conflict["repair_suspects"])

    def test_tiebreak_eliminates_but_routing_verifies(self):
        out = run([("ocr", Modality.OCR, f"ISBN {ISBN}", 0.99),
                   ("doc", Modality.TEXT, f"ISBN {ISBN_BAD}", 0.99)])
        claim = next(c for c in out["corroboration"]
                     if c["kind"] == "identifier_checksum_tiebreak")
        self.assertEqual(claim["eliminated"], [ISBN_BAD])
        self.assertFalse(claim["confirmed"])
        route = next(r for r in out["routing"]
                     if r["kind"] == "identifier_checksum_tiebreak")
        self.assertEqual(route["decision"], "verify")

    def test_well_formed_rivals_checksum_cannot_decide(self):
        out = run([("ocr", Modality.OCR, f"ISBN {ISBN}", 0.95),
                   ("doc", Modality.TEXT, f"ISBN {ISBN_RIVAL}", 0.95)])
        self.assertFalse([c for c in out["corroboration"]
                          if c["kind"].startswith("identifier")])
        conflict = next(c for c in out["conflicts"]
                        if c["kind"] == "identifier_slot_mismatch")
        self.assertIsNone(conflict["survivor"])

    def test_single_bad_reading_conflicts_single_good_is_quiet(self):
        out = run([("ocr", Modality.OCR,
                    "IBAN DE88 3704 0044 0532 0130 00", 0.9)])
        self.assertIn("identifier_checksum_failure",
                      kinds(out, "conflicts"))
        out = run([("ocr", Modality.OCR, f"ISBN {ISBN}", 0.9)])
        self.assertFalse([c for c in out["conflicts"]
                          if c["kind"].startswith("identifier")])
        self.assertFalse([c for c in out["corroboration"]
                          if c["kind"].startswith("identifier")])


if __name__ == "__main__":
    unittest.main()
