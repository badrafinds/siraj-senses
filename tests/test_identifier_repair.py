"""Verhoeff/Damm schemes + identifier repair suspects.

Repair is suspicion, never correction: erasure fills are
reconstructed-not-read, check-position erasures are refused,
transposition/glyph suspects are named with the unrestricted
ambiguity count beside them, and a valid reading gets no repair.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.checkdigit import identifier_check, identifier_repair
from siraj_senses.tools import dispatch


class TestGroupSchemes(unittest.TestCase):
    def test_published_vectors(self):
        self.assertTrue(identifier_check("2363", "verhoeff")["valid"])
        self.assertFalse(identifier_check("2364", "verhoeff")["valid"])
        self.assertTrue(identifier_check("5724", "damm")["valid"])
        self.assertFalse(identifier_check("5725", "damm")["valid"])

    def test_catch_every_single_and_adjacent(self):
        # The property Luhn/GS1 cannot claim: 09<->90 included.
        for scheme in ("verhoeff", "damm"):
            payload = "12345678901"
            valid = [payload + str(d) for d in range(10)
                     if identifier_check(payload + str(d),
                                         scheme)["valid"]]
            self.assertEqual(len(valid), 1, scheme)
            v = valid[0]
            for i in range(len(v)):
                for d in "0123456789":
                    if d != v[i]:
                        self.assertFalse(identifier_check(
                            v[:i] + d + v[i + 1:], scheme)["valid"],
                            (scheme, v, i, d))
                if i + 1 < len(v) and v[i] != v[i + 1]:
                    swapped = v[:i] + v[i + 1] + v[i] + v[i + 2:]
                    self.assertFalse(
                        identifier_check(swapped, scheme)["valid"],
                        (scheme, v, swapped))

    def test_catch_luhn_blind_spot_09_90(self):
        for scheme in ("verhoeff", "damm"):
            payload = "40987654321"
            valid = [payload + str(d) for d in range(10)
                     if identifier_check(payload + str(d),
                                         scheme)["valid"]]
            v = valid[0]
            self.assertIn("09", v)
            self.assertFalse(identifier_check(
                v.replace("09", "90", 1), scheme)["valid"])

    def test_shape_errors_raise(self):
        with self.assertRaises(ValueError):
            identifier_check("236", "verhoeff")
        with self.assertRaises(ValueError):
            identifier_check("572A", "damm")


class TestRepair(unittest.TestCase):
    def test_erasure_fill_reconstructed_not_read(self):
        out = identifier_repair("97831614841?0", "isbn13")
        self.assertEqual(out["status"], "erasure")
        self.assertFalse(out["confirmed"])
        self.assertEqual([c["value"] for c in out["candidates"]],
                         ["9783161484100"])
        self.assertTrue(out["candidates"][0]
                        ["reconstructed_not_read"])

    def test_erasure_at_check_position_refused(self):
        with self.assertRaisesRegex(ValueError, "check position"):
            identifier_repair("978316148410?", "isbn13")
        with self.assertRaisesRegex(ValueError, "check position"):
            identifier_repair("DE?9370400440532013000", "iban")

    def test_two_erasures_refused(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            identifier_repair("9783161484??0", "isbn13")

    def test_valid_reading_gets_no_repair(self):
        out = identifier_repair("9783161484100", "isbn13")
        self.assertEqual(out["status"], "already_valid")
        self.assertEqual(out["candidates"], [])
        self.assertFalse(out["confirmed"])

    def test_transposition_suspect_recovers_original(self):
        original = "9783161484100"
        # 7<->8 (differ by 1): GS1 catches it. 1<->6 would slip
        # through -- digits differing by 5 are GS1's blind spot.
        transposed = (original[:1] + original[2] + original[1]
                      + original[3:])
        self.assertFalse(
            identifier_check(transposed, "isbn13")["valid"])
        out = identifier_repair(transposed, "isbn13")
        kinds = {(c["value"], c["kind"]) for c in out["candidates"]}
        self.assertIn((original, "adjacent_transposition"), kinds)
        self.assertFalse(out["confirmed"])

    def test_glyph_suspects_with_ambiguity_count(self):
        out = identifier_repair("9783161484101", "isbn13")
        self.assertEqual(out["status"], "failing")
        # Mod-10 cannot localise: many unrestricted fixes pass,
        # and the output says so instead of presenting suspects
        # as the answer.
        self.assertGreater(out["unrestricted_substitutions"], 1)
        self.assertFalse(out["localises"])
        for c in out["candidates"]:
            self.assertIn(c["kind"],
                          ("adjacent_transposition",
                           "glyph_confusion_substitution"))

    def test_iban_ambiguity_is_small(self):
        out = identifier_repair("DE89370400440532013001", "iban")
        self.assertEqual(out["status"], "failing")
        self.assertLessEqual(out["unrestricted_substitutions"], 2)

    def test_malformed_raises_not_fakes(self):
        with self.assertRaises(ValueError):
            identifier_repair("97831614841", "isbn13")
        with self.assertRaises(ValueError):
            identifier_repair("9783161484101", "nope")

    def test_tool_repair_and_bad_repair_is_error_data(self):
        out = dispatch("senses_identifier_check",
                       {"value": "97831614841?0", "scheme": "isbn13",
                        "repair": True})
        self.assertEqual(out["candidates"][0]["value"],
                         "9783161484100")
        bad = dispatch("senses_identifier_check",
                       {"value": "978316148410?", "scheme": "isbn13",
                        "repair": True})
        self.assertEqual(bad["error"], "bad_identifier")


if __name__ == "__main__":
    unittest.main()
