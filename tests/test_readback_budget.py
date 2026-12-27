import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (dispatch, eset_reask_positions,
    identifier_words, parse_identifier_reply,
    plan_identifier_readback, readback_next_action,
    splice_identifier_positions)

IBAN = "DE89370400440532013000"

def plan():
    return plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN,
         "eliminated": ["DE88370400440532013000"]}, stakes="high")

class Budget(unittest.TestCase):
    def test_no_history_asks(self):
        out = readback_next_action([])
        self.assertEqual(out["action"], "ask")
        self.assertEqual(out["remaining"], 2)
    def test_one_failure_retries_changed(self):
        out = readback_next_action(["inconclusive"])
        self.assertEqual(out["action"], "retry")
        self.assertEqual(out["strategy"],
                         "shorter_prompt_with_example")
        self.assertEqual(out["remaining"], 1)
    def test_two_failures_escalate_channel_no_prompt(self):
        out = readback_next_action(
            ["inconclusive", "impossible_produced"])
        self.assertEqual(out["action"], "escalate_channel")
        self.assertIsNone(out["prompt"])
        self.assertEqual(out["channels"],
                         ["type", "show", "keypad"])
    def test_no_channel_escalates_human(self):
        out = readback_next_action(
            ["inconclusive"] * 2, channels=[])
        self.assertEqual(out["action"], "escalate_human")
    def test_channel_order_is_callers(self):
        out = readback_next_action(
            ["inconclusive"] * 3, channels=["keypad"])
        self.assertEqual(out["channels"], ["keypad"])
    def test_success_resets_per_step_counter(self):
        out = readback_next_action(
            ["inconclusive", "confirmed"])
        self.assertEqual(out["action"], "done")
        self.assertEqual(out["failures"], 0)
        out = readback_next_action(
            ["inconclusive", "corrected", "inconclusive"])
        self.assertEqual(out["action"], "retry")
        self.assertEqual(out["failures"], 1)
    def test_dict_verdicts_and_targeted_strategy(self):
        out = readback_next_action(
            [{"verdict": "impossible_produced",
              "reask_positions": [1]}])
        self.assertEqual(out["strategy"],
                         "reask_eset_positions_only")
        out = readback_next_action(
            [{"verdict": "group_length_mismatch",
              "reask_groups": [2]}])
        self.assertEqual(out["strategy"],
                         "reask_localised_groups_only")
    def test_unknown_verdict_channel_budget_raise(self):
        with self.assertRaises(ValueError):
            readback_next_action(["maybe"])
        with self.assertRaises(ValueError):
            readback_next_action([], channels=["smoke_signal"])
        with self.assertRaises(ValueError):
            readback_next_action([], budget=0)

class Eset(unittest.TestCase):
    def test_positions_only_eset_letters(self):
        self.assertEqual(
            eset_reask_positions("BE89", ["DE89"]), [1])
        self.assertIsNone(
            eset_reask_positions("DE99", ["DE89"]))  # digit
        self.assertIsNone(
            eset_reask_positions("AE89", ["DE89"]))  # A not E-set
        self.assertIsNone(
            eset_reask_positions("BE8", ["DE89"]))   # length
        self.assertIsNone(
            eset_reask_positions("DE89", ["DE89"]))  # no diff
    def test_impossible_production_names_positions(self):
        produced = "B" + IBAN[1:]
        v = parse_identifier_reply(
            plan(), identifier_words(produced))
        self.assertEqual(v["verdict"], "impossible_produced")
        self.assertEqual(v["reask_positions"], [1])
        self.assertNotIn("delta", v["note"].lower()
                         .split("position")[0][-40:])
    def test_splice_positions_confirms(self):
        produced = "B" + IBAN[1:]
        v = splice_identifier_positions(
            plan(), produced, [1], "delta")
        self.assertEqual(v["verdict"], "confirmed")
        self.assertEqual(v["value"], IBAN)
        self.assertEqual(v["spliced_from_positions"], [1])
    def test_splice_wrong_positions_refused(self):
        with self.assertRaises(ValueError):
            splice_identifier_positions(
                plan(), "B" + IBAN[1:], [2], "echo")
    def test_splice_non_eset_refused(self):
        with self.assertRaises(ValueError):
            splice_identifier_positions(
                plan(), IBAN[:4] + "9" + IBAN[5:], [5], "three")
    def test_splice_wrong_length_journals_nothing(self):
        v = splice_identifier_positions(
            plan(), "B" + IBAN[1:], [1], "delta echo")
        self.assertEqual(v["verdict"], "inconclusive")
        self.assertIsNone(v["journal_outcome"])
    def test_splice_still_checksum_gated(self):
        v = splice_identifier_positions(
            plan(), "B" + IBAN[1:], [1], "bravo")
        self.assertEqual(v["verdict"], "impossible_produced")
        self.assertIsNone(v["journal_outcome"])
    def test_tool_history_and_positions_routes(self):
        out = dispatch("senses_identifier_readback",
                       {"history": ["inconclusive",
                                    "inconclusive"]})
        self.assertEqual(out["action"], "escalate_channel")
        p = plan()
        out = dispatch("senses_identifier_readback",
                       {"plan": p, "prior_produced": "B" + IBAN[1:],
                        "positions": [1], "reply": "delta"})
        self.assertEqual(out["verdict"], "confirmed")

if __name__ == "__main__":
    unittest.main()
