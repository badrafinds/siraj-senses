import json, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (dispatch, escalation_packet,
    identifier_words, parse_identifier_reply, plan_identifier_readback,
    plan_readback, readback_next_action, splice_refused_entry)

IBAN = "DE89370400440532013000"
ELIM = "DE88370400440532013000"
SUSPECT = "DE89370400440532013001"

def plan():
    return plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN, "eliminated": [ELIM],
         "repair_suspects": [SUSPECT]}, stakes="high")

class Packet(unittest.TestCase):
    def test_packet_carries_attempts_and_localisation(self):
        slip = parse_identifier_reply(
            plan(), identifier_words("B" + IBAN[1:]))
        pkt = escalation_packet(plan(), [slip, "impossible_produced"])
        self.assertEqual(pkt["action"], "escalate_channel")
        self.assertEqual(pkt["failures"], 2)
        self.assertEqual(pkt["offered_readings"], [IBAN])
        self.assertEqual(pkt["attempts"][0]["produced"],
                         "B" + IBAN[1:])
        self.assertEqual(pkt["reask_positions"], [1])
        self.assertTrue(any("localised" in d
                            for d in pkt["do_not_reask"]))
        self.assertIn("iban", pkt["whisper"])
    def test_eliminated_and_suspect_contents_never_travel(self):
        pkt = escalation_packet(
            plan(), ["inconclusive", "inconclusive"])
        blob = json.dumps(pkt)
        self.assertNotIn(ELIM, blob)
        self.assertNotIn(SUSPECT, blob)
        self.assertEqual(pkt["eliminated_count"], 1)
        self.assertEqual(pkt["repair_suspect_count"], 1)
    def test_silence_twice_is_dead_channel_type_first(self):
        pkt = escalation_packet(
            plan(), ["inconclusive", "inconclusive"])
        self.assertEqual(pkt["diagnosis"],
                         "voice_channel_suspect")
        self.assertEqual(pkt["recommended_first_channel"], "type")
        self.assertEqual(pkt["failure_kinds"]["no_input"], 2)
    def test_impossible_twice_is_hard_value_keypad_first(self):
        pkt = escalation_packet(
            plan(), ["impossible_produced"] * 2)
        self.assertEqual(pkt["diagnosis"], "value_hard_to_say")
        self.assertEqual(pkt["recommended_first_channel"],
                         "keypad")
    def test_recommendation_respects_available_channels(self):
        pkt = escalation_packet(
            plan(), ["impossible_produced"] * 2,
            channels=["show"])
        self.assertEqual(pkt["recommended_first_channel"], "show")
        self.assertEqual(pkt["channels"], ["show"])
    def test_no_channel_escalates_human_with_packet(self):
        pkt = escalation_packet(
            plan(), ["inconclusive"] * 2, channels=[])
        self.assertEqual(pkt["action"], "escalate_human")
        self.assertIsNone(pkt["recommended_first_channel"])
    def test_refuses_before_budget_exhausted(self):
        with self.assertRaises(ValueError):
            escalation_packet(plan(), ["inconclusive"])
        with self.assertRaises(ValueError):
            escalation_packet(plan(), [])
    def test_caller_requested_escalates_immediately(self):
        pkt = escalation_packet(plan(), [],
                                trigger="caller_requested")
        self.assertEqual(pkt["action"], "escalate_channel")
        self.assertEqual(pkt["failures"], 0)
        self.assertEqual(pkt["diagnosis"], "no_attempts_yet")
    def test_risk_trigger_and_bad_trigger(self):
        pkt = escalation_packet(plan(), ["inconclusive"],
                                trigger="risk", channels=[])
        self.assertEqual(pkt["action"], "escalate_human")
        with self.assertRaises(ValueError):
            escalation_packet(plan(), [], trigger="bored")
    def test_resolved_slot_refuses_even_caller_requested(self):
        with self.assertRaises(ValueError):
            escalation_packet(plan(), ["inconclusive", "confirmed"],
                              trigger="caller_requested")
    def test_attempts_before_last_success_excluded(self):
        pkt = escalation_packet(
            plan(), ["inconclusive", "confirmed",
                     "impossible_produced", "impossible_produced"])
        self.assertEqual(pkt["failures"], 2)
        self.assertEqual(len(pkt["attempts"]), 2)
    def test_splice_refusal_counts_into_budget(self):
        entry = splice_refused_entry("differs in groups [1, 3]")
        out = readback_next_action(["inconclusive", entry])
        self.assertEqual(out["action"], "escalate_channel")
        pkt = escalation_packet(plan(), ["inconclusive", entry])
        self.assertEqual(pkt["failure_kinds"]["shape"], 1)
        self.assertEqual(pkt["diagnosis"], "mixed_failures")
    def test_numeric_plan_packet(self):
        nplan = plan_readback(
            {"slot": "total", "value": None,
             "readings": ["15", "50"], "ambiguous": True},
            stakes="high")
        pkt = escalation_packet(nplan, ["inconclusive"] * 2)
        self.assertEqual(pkt["slot"], "total")
        self.assertEqual(pkt["offered_readings"], ["15", "50"])
        self.assertEqual(pkt["eliminated_count"], 0)
    def test_tool_plan_plus_history_returns_packet(self):
        out = dispatch("senses_identifier_readback",
                       {"plan": plan(),
                        "history": ["inconclusive"] * 2})
        self.assertEqual(out["kind"], "escalation_packet")
        self.assertEqual(out["diagnosis"],
                         "voice_channel_suspect")
        bad = dispatch("senses_identifier_readback",
                       {"plan": plan(), "history": []})
        self.assertEqual(bad["error"], "bad_readback")
    def test_tool_history_alone_still_next_action(self):
        out = dispatch("senses_identifier_readback",
                       {"history": ["inconclusive"]})
        self.assertEqual(out["action"], "retry")

if __name__ == "__main__":
    unittest.main()
