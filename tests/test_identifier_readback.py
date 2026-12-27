"""Identifier outcome loop: NATO encoding-switch read-back.
Eliminated readings and repair suspects are never offered; a
produced value failing its own checksum journals nothing;
verdicts journal per source so credibility learns."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, Modality, SenseEvent,
                          apply_identifier_readback, dispatch,
                          fuse, identifier_words,
                          parse_identifier_reply,
                          plan_identifier_readback, tool_schemas)

ISBN = "9780306406157"
ISBN_BAD = "9780306406158"
ISBN_RIVAL = "9791090636071"
IBAN = "DE89370400440532013000"
IBAN_BAD = "DE88370400440532013000"


def fused(rows):
    return fuse([SenseEvent(mod, "x", 0.95, text=text, source=src)
                 for src, mod, text in rows])


def tiebreak_plan():
    out = fused([("ocr", Modality.OCR, f"ISBN {ISBN}"),
                 ("doc", Modality.TEXT, f"ISBN {ISBN_BAD}")])
    claim = next(c for c in out["corroboration"]
                 if c["kind"] == "identifier_checksum_tiebreak")
    return plan_identifier_readback(claim)


class Words(unittest.TestCase):
    def test_nato_and_digit_words(self):
        self.assertEqual(identifier_words("DE89"),
                         "delta echo eight nine")
        self.assertEqual(identifier_words("978-0"),
                         "nine seven eight zero")

    def test_non_alphanumeric_refused(self):
        with self.assertRaises(ValueError):
            identifier_words("DE89!")


class Planning(unittest.TestCase):
    def test_tiebreak_offers_survivor_never_eliminated(self):
        plan = tiebreak_plan()
        self.assertEqual(plan["mode"], "explicit")
        self.assertEqual([r["value"] for r in plan["readings"]],
                         [ISBN])
        self.assertEqual(plan["eliminated"], [ISBN_BAD])
        self.assertNotIn(identifier_words(ISBN_BAD),
                         plan["prompt"])
        self.assertIn(identifier_words(ISBN), plan["prompt"])

    def test_agreement_implicit_low_high_explicit(self):
        out = fused([("ocr", Modality.OCR, f"ISBN {ISBN}"),
                     ("asr", Modality.SPEECH,
                      "isbn nine seven eight zero three zero six "
                      "four zero six one five seven")])
        claim = next(c for c in out["corroboration"]
                     if c["kind"] == "identifier_slot_agreement")
        self.assertEqual(plan_identifier_readback(claim)["mode"],
                         "implicit")
        self.assertEqual(
            plan_identifier_readback(claim, "high")["mode"],
            "explicit")

    def test_rivals_both_offered(self):
        out = fused([("ocr", Modality.OCR, f"ISBN {ISBN}"),
                     ("doc", Modality.TEXT, f"ISBN {ISBN_RIVAL}")])
        conflict = next(c for c in out["conflicts"]
                        if c["kind"] == "identifier_slot_mismatch")
        plan = plan_identifier_readback(conflict)
        self.assertEqual({r["value"] for r in plan["readings"]},
                         {ISBN, ISBN_RIVAL})
        self.assertEqual(plan["scheme"], "isbn13")

    def test_checksum_failure_offers_nothing_suspects_unspoken(self):
        out = fused([("ocr", Modality.OCR, f"IBAN {IBAN_BAD}")])
        conflict = next(c for c in out["conflicts"]
                        if c["kind"] ==
                        "identifier_checksum_failure")
        plan = plan_identifier_readback(conflict)
        self.assertEqual(plan["readings"], [])
        self.assertEqual(plan["eliminated"], [IBAN_BAD])
        for suspect in plan["repair_suspects"]:
            self.assertNotIn(identifier_words(suspect),
                             plan["prompt"])
        self.assertNotIn(identifier_words(IBAN_BAD),
                         plan["prompt"])

    def test_empty_item_and_bad_stakes_raise(self):
        with self.assertRaises(ValueError):
            plan_identifier_readback({"slot": "isbn"})
        with self.assertRaises(ValueError):
            plan_identifier_readback({"value": ISBN}, "urgent")


class Judging(unittest.TestCase):
    def test_produced_survivor_confirms(self):
        verdict = parse_identifier_reply(
            tiebreak_plan(), identifier_words(ISBN))
        self.assertEqual(verdict["verdict"], "confirmed")
        self.assertEqual(verdict["journal_outcome"], "verified")

    def test_nato_iban_confirms_typed_counts(self):
        plan = plan_identifier_readback(
            {"slot": "iban", "scheme": "iban", "value": IBAN,
             "kind": "identifier_checksum_tiebreak",
             "eliminated": [IBAN_BAD]})
        self.assertEqual(parse_identifier_reply(
            plan, identifier_words(IBAN))["verdict"], "confirmed")
        self.assertEqual(parse_identifier_reply(
            plan, IBAN.lower())["verdict"], "confirmed")

    def test_yes_and_bare_letters_inconclusive(self):
        plan = tiebreak_plan()
        for reply in ("yes", "roger, correct", "bee vee pee", ""):
            self.assertEqual(
                parse_identifier_reply(plan, reply)["verdict"],
                "inconclusive", reply)

    def test_fragment_is_inconclusive_not_corrected(self):
        verdict = parse_identifier_reply(tiebreak_plan(),
                                         "nine seven eight")
        self.assertEqual(verdict["verdict"], "inconclusive")

    def test_producing_eliminated_is_impossible(self):
        verdict = parse_identifier_reply(
            tiebreak_plan(), identifier_words(ISBN_BAD))
        self.assertEqual(verdict["verdict"],
                         "impossible_produced")
        self.assertIsNone(verdict["journal_outcome"])

    def test_produced_checksum_failure_is_impossible(self):
        other_bad = "9780306406159"  # never offered, still fails
        verdict = parse_identifier_reply(
            tiebreak_plan(), identifier_words(other_bad))
        self.assertEqual(verdict["verdict"],
                         "impossible_produced")

    def test_produced_rival_value_corrects(self):
        verdict = parse_identifier_reply(
            tiebreak_plan(), identifier_words(ISBN_RIVAL))
        self.assertEqual(verdict["verdict"], "corrected")
        self.assertEqual(verdict["value"], ISBN_RIVAL)


class Journaling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.journal = EventJournal(f"{self.tmp.name}/j.db")
        self.sources = {ISBN: "ocr", ISBN_BAD: "doc"}

    def tearDown(self):
        self.journal.close()
        self.tmp.cleanup()

    def test_confirmed_credits_winner_refutes_eliminated(self):
        out = apply_identifier_readback(
            self.journal, tiebreak_plan(),
            identifier_words(ISBN), self.sources)
        recorded = {r["source"]: r["verified"]
                    for r in out["recorded"]}
        self.assertEqual(recorded, {"ocr": True, "doc": False})

    def test_corrected_refutes_everyone(self):
        out = apply_identifier_readback(
            self.journal, tiebreak_plan(),
            identifier_words(ISBN_RIVAL), self.sources)
        recorded = {r["source"]: r["verified"]
                    for r in out["recorded"]}
        self.assertEqual(recorded, {"ocr": False, "doc": False})

    def test_impossible_and_inconclusive_record_nothing(self):
        for reply in (identifier_words(ISBN_BAD), "yes"):
            out = apply_identifier_readback(
                self.journal, tiebreak_plan(), reply,
                self.sources)
            self.assertEqual(out["recorded"], [], reply)

    def test_unknown_source_key_raises(self):
        with self.assertRaises(ValueError):
            apply_identifier_readback(
                self.journal, tiebreak_plan(),
                identifier_words(ISBN), {"000": "ocr"})


class Wiring(unittest.TestCase):
    def test_tool_plan_judge_and_sources_gate(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_identifier_readback", names)
        plan = dispatch("senses_identifier_readback", {"item": {
            "slot": "isbn", "scheme": "isbn13", "value": ISBN,
            "kind": "identifier_checksum_tiebreak",
            "eliminated": [ISBN_BAD]}})
        self.assertEqual(plan["mode"], "explicit")
        verdict = dispatch("senses_identifier_readback", {
            "plan": plan, "reply": identifier_words(ISBN)})
        self.assertEqual(verdict["verdict"], "confirmed")
        gated = dispatch("senses_identifier_readback", {
            "plan": plan, "reply": "yes",
            "sources": {ISBN: "ocr"}})
        self.assertEqual(gated["error"], "bad_readback")


if __name__ == "__main__":
    unittest.main()
