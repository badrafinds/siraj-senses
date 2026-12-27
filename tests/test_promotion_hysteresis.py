import contextlib, io, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          learned_channel_order,
                          plan_identifier_readback,
                          repeat_ask_field_ranking)
from siraj_senses.cli import main as cli_main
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


def outcome(pkt, days_ago, field="diagnosis", channel="type"):
    return escalation_outcome(
        pkt, channel, True,
        repeat_asked=[field] if field else [],
        ts=NOW - days_ago * DAY)


class TestAsymmetricDecay(unittest.TestCase):
    def test_layout_evidence_ages_slower_than_channel(self):
        _, pkt = packet()
        # 45 days old: field weight 2 x 0.5**(45/60) ~= 1.19
        # still promotes; channel weight 2 x 0.5**(45/30) ~=
        # 0.71 is far under the 1.5 learned bar.
        outs = [outcome(pkt, 45), outcome(pkt, 46)]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        self.assertEqual(rank["half_life_days"], 60.0)
        self.assertEqual(rank["promoted_field"], "diagnosis")
        learned = learned_channel_order(
            outs, slot="iban", now=NOW)
        self.assertEqual(learned["half_life_days"], 30.0)
        self.assertEqual(learned["basis"],
                         "failure_kind_heuristic")

    def test_packet_uses_both_half_lives(self):
        plan, pkt = packet()
        outs = [outcome(pkt, 45), outcome(pkt, 46)]
        pkt2 = escalation_packet(
            plan, ["impossible_produced"] * 2,
            outcomes=outs, now=NOW)
        self.assertEqual(pkt2["promoted_field"], "diagnosis")
        self.assertEqual(
            pkt2["repeat_ask_fields"]["half_life_days"], 60.0)
        self.assertEqual(
            pkt2["learned_channel"]["half_life_days"], 30.0)
        self.assertEqual(pkt2["channel_basis"],
                         "failure_kind_heuristic")


class TestHysteresis(unittest.TestCase):
    def test_incumbent_holds_in_deadband(self):
        _, pkt = packet()
        # 2 x 0.5**(90/60) ~= 0.71: below the 1.0 promotion
        # bar, above the 0.5 demotion bar.
        outs = [outcome(pkt, 90), outcome(pkt, 90)]
        fresh = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        self.assertIsNone(fresh["promoted_field"])
        held = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        self.assertEqual(held["promoted_field"], "diagnosis")
        self.assertEqual(held["promotion_basis"],
                         "hysteresis_hold")

    def test_incumbent_demoted_below_deadband(self):
        _, pkt = packet()
        outs = [outcome(pkt, 150), outcome(pkt, 150)]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(rank["promotion_basis"],
                         "incumbent_demoted_below_deadband")

    def test_small_margin_challenger_does_not_flip_whisper(self):
        plan, pkt = packet()
        outs = [outcome(pkt, 90), outcome(pkt, 90),
                outcome(pkt, 30, field="open_issue"),
                outcome(pkt, 30, field="open_issue")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        # Challenger out-ranks on evidence (~1.41 vs ~0.71)
        # but by less than a full promotion bar: no flip-flop.
        self.assertEqual(rank["fields_ranked"][0]["field"],
                         "open_issue")
        self.assertEqual(rank["promoted_field"], "diagnosis")
        pkt2 = escalation_packet(
            plan, ["impossible_produced"] * 2, outcomes=outs,
            now=NOW, currently_promoted="diagnosis")
        self.assertTrue(pkt2["whisper"].startswith(
            "check first: diagnosis="))

    def test_full_margin_challenger_displaces(self):
        _, pkt = packet()
        outs = [outcome(pkt, 90), outcome(pkt, 91),
                outcome(pkt, 1, field="open_issue"),
                outcome(pkt, 2, field="open_issue"),
                outcome(pkt, 3, field="open_issue")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        self.assertEqual(rank["promoted_field"], "open_issue")
        self.assertEqual(rank["promotion_basis"],
                         "challenger_displaced_incumbent")

    def test_unknown_incumbent_raises(self):
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking(
                [], now=NOW, currently_promoted="caller_name")


class TestPerReceiverSlicing(unittest.TestCase):
    def test_one_receiver_reasks_other_clean_not_layout(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 1, channel="human"),
                outcome(pkt, 1, field=None, channel="type"),
                outcome(pkt, 1, field=None, channel="type")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        top = rank["fields_ranked"][0]
        self.assertTrue(top["receiver_concentrated"])
        self.assertTrue(top["receiver_specific"])
        self.assertEqual(top["clean_receivers"], ["type"])
        self.assertEqual(
            top["by_receiver"]["human"]["avoidable_reasks"], 2)
        self.assertFalse(top["promotable"])
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(rank["acknowledged_by_receiver"],
                         {"human": 2, "type": 2})

    def test_concentration_without_counterevidence_promotes(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="human"),
                outcome(pkt, 1, field=None, channel="type")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        top = rank["fields_ranked"][0]
        self.assertTrue(top["receiver_concentrated"])
        # One clean handoff elsewhere is not counter-evidence.
        self.assertFalse(top["receiver_specific"])
        self.assertEqual(rank["promoted_field"], "diagnosis")

    def test_evidence_spanning_receivers_promotes(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="type"),
                outcome(pkt, 1, field=None, channel="show"),
                outcome(pkt, 1, field=None, channel="show")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        self.assertFalse(
            rank["fields_ranked"][0]["receiver_specific"])
        self.assertEqual(rank["promoted_field"], "diagnosis")

    def test_receiver_specific_incumbent_loses_hold(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 1, channel="human"),
                outcome(pkt, 1, field=None, channel="type"),
                outcome(pkt, 1, field=None, channel="type")]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(rank["promotion_basis"],
                         "incumbent_receiver_specific")


class TestToolAndCli(unittest.TestCase):
    def test_tool_route_carries_incumbent(self):
        _, pkt = packet()
        outs = [outcome(pkt, 90), outcome(pkt, 90)]
        out = dispatch("senses_identifier_readback",
                       {"outcomes": outs, "field_ranking": True,
                        "slot": "iban", "now": NOW,
                        "currently_promoted": "diagnosis"})
        self.assertEqual(out["promoted_field"], "diagnosis")
        self.assertEqual(out["promotion_basis"],
                         "hysteresis_hold")
        self.assertEqual(out["half_life_days"], 60.0)

    def test_cli_field_ranking_with_incumbent(self):
        _, pkt = packet()
        outs = [outcome(pkt, 90), outcome(pkt, 90)]
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/outcomes.json"
            pathlib.Path(path).write_text(json.dumps(outs))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["readback", path,
                               "--field-ranking",
                               "--slot", "iban",
                               "--now", str(NOW),
                               "--currently-promoted",
                               "diagnosis"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["promoted_field"], "diagnosis")
        self.assertEqual(payload["promotion_basis"],
                         "hysteresis_hold")


if __name__ == "__main__":
    unittest.main()
