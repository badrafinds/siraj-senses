import json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, dispatch, escalation_outcome,
    escalation_packet, learned_channel_order,
    plan_identifier_readback, record_escalation_outcome)
from siraj_senses.cli import main as cli_main

IBAN = "DE89370400440532013000"

def packet(history=("impossible_produced",) * 2, **kw):
    plan = plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN,
         "eliminated": ["DE88370400440532013000"]}, stakes="high")
    return escalation_packet(plan, list(history), **kw)

def outcome(channel="type", resolved=True, **kw):
    return escalation_outcome(packet(), channel, resolved, **kw)

class Outcome(unittest.TestCase):
    def test_resolved_clean_credits_channel(self):
        o = outcome()
        self.assertEqual(o["verdict"], "resolved_clean")
        self.assertTrue(o["credits_channel"])
        self.assertEqual(o["slot"], "iban")

    def test_avoidable_repeat_is_resolved_with_repeat(self):
        o = outcome(repeat_asked=["offered_readings"])
        self.assertEqual(o["verdict"], "resolved_with_repeat")
        self.assertEqual(o["avoidable_repeat_count"], 1)

    def test_policy_reverification_not_packet_failure(self):
        o = outcome(repeat_asked=[{
            "field": "offered_readings",
            "reason": "policy_reverification"}])
        self.assertEqual(o["verdict"], "resolved_clean")
        self.assertEqual(o["avoidable_repeat_count"], 0)
        self.assertFalse(
            o["repeat_asked"][0]["counts_against_handoff"])

    def test_unacknowledged_credits_nobody_even_if_resolved(self):
        o = outcome(acknowledged=False)
        self.assertEqual(o["verdict"], "unacknowledged")
        self.assertFalse(o["credits_channel"])

    def test_unresolved_acknowledged(self):
        self.assertEqual(outcome(resolved=False)["verdict"],
                         "unresolved")

    def test_repeat_of_missing_field_raises(self):
        # reask_groups is empty in this packet: missing, not repeat
        with self.assertRaises(ValueError):
            outcome(repeat_asked=["reask_groups"])
        with self.assertRaises(ValueError):
            outcome(repeat_asked=["caller_mood"])

    def test_bad_channel_reason_and_packet_raise(self):
        with self.assertRaises(ValueError):
            outcome(channel="smoke_signal")
        with self.assertRaises(ValueError):
            outcome(repeat_asked=[{"field": "slot",
                                   "reason": "curiosity"}])
        with self.assertRaises(ValueError):
            escalation_outcome({"kind": "plan"}, "type", True)
        # human is always a legal destination
        self.assertEqual(outcome(channel="human")["channel"],
                         "human")

class LearnedOrder(unittest.TestCase):
    def test_no_data_rate_none_heuristic_basis(self):
        out = learned_channel_order([], slot="iban")
        self.assertIsNone(out["repeat_ask_rate"])
        self.assertEqual(out["basis"], "failure_kind_heuristic")
        self.assertEqual(out["recommended_first_channel"], "type")

    def test_one_win_is_anecdote_two_wins_learn(self):
        one = learned_channel_order([outcome()], slot="iban",
                                    scheme="iban")
        self.assertEqual(one["basis"], "failure_kind_heuristic")
        two = learned_channel_order([outcome(), outcome()],
                                    slot="iban", scheme="iban")
        self.assertEqual(two["basis"], "learned_from_outcomes")
        self.assertEqual(two["recommended_first_channel"], "type")

    def test_other_slot_or_scheme_never_counts(self):
        outs = [outcome(), outcome()]
        out = learned_channel_order(outs, slot="total")
        self.assertEqual(out["matched_outcomes"], 0)
        out = learned_channel_order(outs, slot="iban",
                                    scheme="isbn13")
        self.assertEqual(out["matched_outcomes"], 0)

    def test_unacknowledged_neither_credits_nor_denominator(self):
        outs = [outcome(acknowledged=False)] * 3
        out = learned_channel_order(outs, slot="iban")
        self.assertEqual(out["unacknowledged_handoffs"], 3)
        self.assertEqual(out["acknowledged_handoffs"], 0)
        self.assertIsNone(out["repeat_ask_rate"])
        self.assertEqual(out["basis"], "failure_kind_heuristic")

    def test_repeat_rate_avoidable_over_acknowledged(self):
        outs = [outcome(repeat_asked=["slot"]), outcome(),
                outcome(repeat_asked=[{
                    "field": "slot",
                    "reason": "policy_reverification"}]),
                outcome(acknowledged=False)]
        out = learned_channel_order(outs, slot="iban")
        self.assertEqual(out["repeat_ask_rate"], round(1 / 3, 4))

    def test_failed_channel_loses_to_proven_one(self):
        outs = ([outcome(channel="keypad", resolved=False)] * 2
                + [outcome(channel="type")] * 2)
        out = learned_channel_order(outs, slot="iban")
        self.assertEqual(out["recommended_first_channel"], "type")
        scores = {c["channel"]: c["score"]
                  for c in out["channels_ranked"]}
        self.assertLess(scores["keypad"], scores["type"])

    def test_packet_uses_learned_channel_over_heuristic(self):
        # impossible x2 heuristic says keypad first; type resolved
        # this slot twice, so evidence outranks the guess.
        pkt = packet(outcomes=[outcome(), outcome()])
        self.assertEqual(pkt["diagnosis"], "value_hard_to_say")
        self.assertEqual(pkt["recommended_first_channel"], "type")
        self.assertEqual(pkt["channel_basis"],
                         "learned_from_outcomes")
        plain = packet()
        self.assertEqual(plain["recommended_first_channel"],
                         "keypad")
        self.assertEqual(plain["channel_basis"],
                         "failure_kind_heuristic")

class JournalToolCli(unittest.TestCase):
    def test_journal_round_trip_and_record_helper(self):
        with tempfile.TemporaryDirectory() as d:
            j = EventJournal(f"{d}/j.db")
            o = record_escalation_outcome(
                j, packet(), "type", True,
                repeat_asked=["offered_readings"])
            self.assertTrue(o["journaled"])
            rows = j.escalations(slot="iban")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["avoidable_repeat_count"], 1)
            self.assertTrue(rows[0]["resolved"])
            self.assertEqual(j.escalations(slot="total"), [])
            with self.assertRaises(ValueError):
                j.record_escalation({"kind": "nope"})
            j.close()

    def test_tool_outcome_and_learned_routes(self):
        pkt = packet()
        out = dispatch("senses_identifier_readback",
                       {"packet": pkt, "outcome_channel": "type",
                        "resolved": True})
        self.assertEqual(out["verdict"], "resolved_clean")
        bad = dispatch("senses_identifier_readback",
                       {"packet": pkt, "outcome_channel": "fax",
                        "resolved": True})
        self.assertEqual(bad["error"], "bad_readback")
        learned = dispatch("senses_identifier_readback",
                           {"outcomes": [outcome(), outcome()],
                            "slot": "iban", "scheme": "iban"})
        self.assertEqual(learned["basis"],
                         "learned_from_outcomes")

    def test_cli_outcome_journals_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            pf = f"{d}/packet.json"
            pathlib.Path(pf).write_text(json.dumps(packet()))
            import contextlib, io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["readback", pf,
                               "--outcome-channel", "type",
                               "--resolved", "--db", f"{d}/j.db",
                               "--repeat-asked",
                               "offered_readings"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["verdict"],
                             "resolved_with_repeat")
            j = EventJournal(f"{d}/j.db")
            self.assertEqual(len(j.escalations()), 1)
            j.close()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["readback", pf,
                               "--outcome-channel", "human",
                               "--unacknowledged"])
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(buf.getvalue())["verdict"],
                             "unacknowledged")

if __name__ == "__main__":
    unittest.main()
