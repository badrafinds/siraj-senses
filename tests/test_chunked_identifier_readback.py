import pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, apply_identifier_readback,
    chunked_identifier_words, dispatch, identifier_chunks,
    identifier_words, parse_identifier_reply,
    plan_identifier_readback, splice_identifier_group)

IBAN = "DE89370400440532013000"  # published example, mod-97 valid
BAD = "DE88370400440532013000"
GROUPS = ["delta echo eight nine", "three seven zero four",
          "zero zero four four", "zero five three two",
          "zero one three zero", "zero zero"]

def plan():
    return plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN, "eliminated": [BAD]},
        stakes="high")

class Chunked(unittest.TestCase):
    def test_chunks_match_printed_iban_groups(self):
        self.assertEqual(identifier_chunks(IBAN),
                         ["DE89","3704","0044","0532","0130","00"])
    def test_last_group_variable_never_padded(self):
        self.assertEqual(identifier_chunks("ABCDE"), ["ABCD","E"])
    def test_chunk_size_refuses_tiny(self):
        with self.assertRaises(ValueError): identifier_chunks(IBAN, 1)
    def test_grouped_words_carry_boundary_marker(self):
        self.assertIn("-- next group --", chunked_identifier_words(IBAN))
    def test_long_plan_chunked_prompt_grouped(self):
        p = plan()
        self.assertTrue(p["readings"][0]["chunked"])
        self.assertEqual(p["readings"][0]["chunk_lengths"],
                         [4,4,4,4,4,2])
        self.assertIn("next group", p["prompt"])
        self.assertNotIn(identifier_words(BAD), p["prompt"])
    def test_short_isbn_not_chunked(self):
        p = plan_identifier_readback(
            {"kind": "identifier_checksum_tiebreak", "slot": "isbn",
             "scheme": "isbn13", "survivor": "9780306406157",
             "eliminated": ["9780306406158"]})
        self.assertFalse(p["readings"][0]["chunked"])
        self.assertNotIn("next group", p["prompt"])
    def test_boundary_echo_confirms(self):
        v = parse_identifier_reply(plan(), " next ".join(GROUPS))
        self.assertEqual(v["verdict"], "confirmed")
        self.assertEqual(v["reask_groups"], [])
    def test_flat_production_still_confirms(self):
        v = parse_identifier_reply(plan(), identifier_words(IBAN))
        self.assertEqual(v["verdict"], "confirmed")
    def test_wrong_length_group_localised_before_checksum(self):
        g = list(GROUPS); g[1] = "three seven zero"
        v = parse_identifier_reply(plan(), " next ".join(g))
        self.assertEqual(v["verdict"], "group_length_mismatch")
        self.assertEqual(v["reask_groups"], [2])
        self.assertIsNone(v["journal_outcome"])
    def test_extra_group_localised(self):
        v = parse_identifier_reply(
            plan(), " next ".join(GROUPS + ["one"]))
        self.assertEqual(v["verdict"], "group_length_mismatch")
        self.assertIn(7, v["reask_groups"])
    def test_checksum_failure_names_only_differing_group(self):
        g = list(GROUPS); g[1] = "three seven zero five"
        v = parse_identifier_reply(plan(), " next ".join(g))
        self.assertEqual(v["verdict"], "impossible_produced")
        self.assertEqual(v["differing_groups"], [2])
        self.assertEqual(v["reask_groups"], [2])
        self.assertNotIn("3704", v["note"])  # contents never spoken
    def test_splice_reproduced_group_confirms(self):
        v = splice_identifier_group(
            plan(), "DE89370500440532013000", 2, GROUPS[1])
        self.assertEqual(v["verdict"], "confirmed")
        self.assertEqual(v["spliced_from_group"], 2)
    def test_splice_wrong_group_length_journals_nothing(self):
        v = splice_identifier_group(
            plan(), "DE89370500440532013000", 2, "three seven")
        self.assertEqual(v["verdict"], "group_length_mismatch")
        self.assertIsNone(v["journal_outcome"])
    def test_splice_refuses_multi_group_difference(self):
        with self.assertRaises(ValueError):
            splice_identifier_group(
                plan(), "DE88370500440532013000", 2, GROUPS[1])
    def test_splice_still_checksum_gated(self):
        v = splice_identifier_group(
            plan(), "DE89370500440532013000", 2,
            "three seven zero six")
        self.assertEqual(v["verdict"], "impossible_produced")
        self.assertEqual(v["reask_groups"], [2])
    def test_group_mismatch_apply_records_nothing(self):
        g = list(GROUPS); g[1] = "three seven zero"
        with tempfile.TemporaryDirectory() as tmp:
            j = EventJournal(f"{tmp}/j.db")
            v = apply_identifier_readback(
                j, plan(), " next ".join(g),
                {IBAN: "ocr", BAD: "doc"})
            self.assertEqual(v["recorded"], [])
            j.close()
    def test_tool_splice_route(self):
        v = dispatch("senses_identifier_readback",
                     {"plan": plan(),
                      "prior_produced": "DE89370500440532013000",
                      "group_index": 2, "reply": GROUPS[1]})
        self.assertEqual(v["verdict"], "confirmed")

if __name__ == "__main__":
    unittest.main()
