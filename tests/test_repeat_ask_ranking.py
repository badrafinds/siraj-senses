import pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, escalation_outcome,
                          escalation_packet, learned_channel_order,
                          learned_starting_budget,
                          plan_identifier_readback,
                          readback_next_action,
                          repeat_ask_field_ranking)
from siraj_senses.tools import dispatch

IBAN = "DE89370400440532013000"
NOW = 1_800_000_000
DAY = 86400


def packet():
    plan = plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN,
         "eliminated": ["DE88370400440532013000"]}, stakes="high")
    return plan, escalation_packet(
        plan, ["impossible_produced"] * 2)


def outcome(pkt, days_ago=None, field="diagnosis",
            reason="avoidable", channel="type", resolved=True,
            acked=True):
    repeat = ([{"field": field, "reason": reason}]
              if field else [])
    return escalation_outcome(
        pkt, channel, resolved, acknowledged=acked,
        repeat_asked=repeat,
        ts=None if days_ago is None else NOW - days_ago * DAY)


class TestFieldRanking(unittest.TestCase):
    def test_recent_avoidable_reasks_promote_one_field(self):
        _, pkt = packet()
        outs = [outcome(pkt, 5), outcome(pkt, 10)]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", scheme="iban", now=NOW)
        self.assertEqual(rank["promoted_field"], "diagnosis")
        self.assertEqual(
            rank["fields_ranked"][0]["avoidable_reasks"], 2)
        self.assertEqual(
            rank["fields_ranked"][0]["avoidable_rate"], 1.0)

    def test_one_reask_is_anecdote_not_promotion(self):
        _, pkt = packet()
        rank = repeat_ask_field_ranking(
            [outcome(pkt, 1)], slot="iban", now=NOW)
        self.assertIsNone(rank["promoted_field"])

    def test_stale_reasks_do_not_promote(self):
        _, pkt = packet()
        outs = [outcome(pkt, 120), outcome(pkt, 120)]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertIsNone(rank["promoted_field"])
        self.assertLess(
            rank["fields_ranked"][0]
            ["effective_avoidable_reasks"], 1.0)

    def test_policy_reverification_never_promotes(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, reason="policy_reverification"),
                outcome(pkt, 1, reason="policy_reverification")]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(
            rank["fields_ranked"][0]["excluded_reasks"], 2)
        self.assertEqual(
            rank["fields_ranked"][0]["avoidable_rate"], 0.0)

    def test_unacknowledged_cannot_be_reasked_from(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, acked=False),
                outcome(pkt, 1, acked=False)]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertEqual(rank["acknowledged_handoffs"], 0)
        self.assertEqual(rank["fields_ranked"], [])
        self.assertIsNone(rank["promoted_field"])

    def test_no_data_rate_none_never_fake_zero(self):
        rank = repeat_ask_field_ranking([], slot="iban", now=NOW)
        self.assertEqual(rank["fields_ranked"], [])
        self.assertIsNone(rank["promoted_field"])

    def test_unknown_field_raises(self):
        bad = {"slot": "iban", "acknowledged": True, "ts": NOW,
               "repeat_asked": [{"field": "caller_name",
                                 "reason": "avoidable",
                                 "counts_against_handoff": True}]}
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking([bad], slot="iban", now=NOW)

    def test_future_ts_and_missing_now_raise(self):
        _, pkt = packet()
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking(
                [outcome(pkt, -1)], slot="iban", now=NOW)
        # no now: latest dated outcome is the reference, so a
        # single fresh re-ask still cannot promote (anecdote)
        rank = repeat_ask_field_ranking(
            [outcome(pkt, 1)], slot="iban")
        self.assertIsNone(rank["promoted_field"])
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking(
                [outcome(pkt, 1)], slot="iban", now=NOW,
                half_life_days=0)

    def test_undated_weighs_one_and_is_counted(self):
        _, pkt = packet()
        outs = [outcome(pkt), outcome(pkt)]
        rank = repeat_ask_field_ranking(outs, slot="iban")
        self.assertEqual(rank["undated_outcomes"], 2)
        # Undated re-asks weigh 1 but prove no day span, so
        # the debounce blocks fresh promotion honestly.
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(rank["promotion_basis"],
                         "debounce_single_episode")

    def test_only_one_field_promoted_top_wins(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1), outcome(pkt, 2),
                outcome(pkt, 1, field="open_issue"),
                outcome(pkt, 2, field="open_issue"),
                outcome(pkt, 3, field="open_issue")]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertEqual(rank["promoted_field"], "open_issue")
        self.assertEqual(len(rank["fields_ranked"]), 2)


class TestChannelDecay(unittest.TestCase):
    def test_recent_wins_learn_stale_wins_do_not(self):
        _, pkt = packet()
        recent = [outcome(pkt, 5, field=None),
                  outcome(pkt, 10, field=None)]
        learned = learned_channel_order(
            recent, slot="iban", now=NOW)
        self.assertEqual(learned["basis"], "learned_from_outcomes")
        stale = [outcome(pkt, 120, field=None),
                 outcome(pkt, 120, field=None)]
        learned = learned_channel_order(
            stale, slot="iban", now=NOW)
        self.assertEqual(learned["basis"],
                         "failure_kind_heuristic")
        top = learned["channels_ranked"][0]
        self.assertEqual(top["resolved"], 2)  # raw kept honest
        self.assertLess(top["effective_resolved"], 1.5)

    def test_decay_none_disables(self):
        _, pkt = packet()
        stale = [outcome(pkt, 3650, field=None),
                 outcome(pkt, 3650, field=None)]
        learned = learned_channel_order(
            stale, slot="iban", now=NOW, half_life_days=None)
        self.assertEqual(learned["basis"], "learned_from_outcomes")

    def test_starting_budget_respects_decay(self):
        _, pkt = packet()
        stale = [outcome(pkt, 120, field=None),
                 outcome(pkt, 120, field=None)]
        start = learned_starting_budget(
            stale, slot="iban", scheme="iban", now=NOW)
        self.assertEqual(start["voice_budget"], 1)
        self.assertEqual(
            start["basis"], "repeated_escalation_reduced_budget")
        nxt = readback_next_action(
            [], outcomes=stale, slot="iban", scheme="iban",
            now=NOW)
        self.assertNotEqual(nxt["action"], "escalate_channel")


class TestPacketPromotion(unittest.TestCase):
    def test_promoted_field_leads_whisper_with_safe_detail(self):
        plan, pkt = packet()
        outs = [outcome(pkt, 5), outcome(pkt, 10)]
        pkt2 = escalation_packet(
            plan, ["impossible_produced"] * 2,
            outcomes=outs, now=NOW)
        self.assertEqual(pkt2["promoted_field"], "diagnosis")
        self.assertTrue(pkt2["whisper"].startswith(
            "check first: diagnosis=value_hard_to_say"))
        self.assertIn("do not re-ask it", pkt2["whisper"])

    def test_menu_risk_field_contents_never_in_whisper(self):
        plan, pkt = packet()
        outs = [outcome(pkt, 1, field="offered_readings"),
                outcome(pkt, 2, field="offered_readings")]
        pkt2 = escalation_packet(
            plan, ["impossible_produced"] * 2,
            outcomes=outs, now=NOW)
        self.assertEqual(pkt2["promoted_field"],
                         "offered_readings")
        self.assertIn("check first: offered_readings "
                      "(in packet)", pkt2["whisper"])
        self.assertNotIn(IBAN, pkt2["whisper"])

    def test_no_outcomes_no_promotion(self):
        _, pkt = packet()
        self.assertIsNone(pkt["promoted_field"])
        self.assertIsNone(pkt["repeat_ask_fields"])


class TestJournalAndTool(unittest.TestCase):
    def test_journal_preserves_outcome_ts(self):
        _, pkt = packet()
        with tempfile.TemporaryDirectory() as d:
            j = EventJournal(f"{d}/j.db")
            j.record_escalation(outcome(pkt, 5))
            j.record_escalation(outcome(pkt, 6))
            rows = j.escalations(slot="iban")
            j.close()
        self.assertEqual(rows[0]["ts"], NOW - 5 * DAY)
        rank = repeat_ask_field_ranking(
            rows, slot="iban", now=NOW)
        self.assertEqual(rank["promoted_field"], "diagnosis")

    def test_tool_field_ranking_route(self):
        _, pkt = packet()
        outs = [outcome(pkt, 5), outcome(pkt, 10)]
        out = dispatch("senses_identifier_readback",
                       {"outcomes": outs, "field_ranking": True,
                        "slot": "iban", "scheme": "iban",
                        "now": NOW})
        self.assertEqual(out["promoted_field"], "diagnosis")
        bad = dispatch("senses_identifier_readback",
                       {"outcomes": outs, "field_ranking": True,
                        "slot": "iban", "now": NOW,
                        "half_life_days": 0})
        self.assertEqual(bad["error"], "bad_readback")


if __name__ == "__main__":
    unittest.main()
