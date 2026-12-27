import contextlib, io, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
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


class TestDebounce(unittest.TestCase):
    def test_one_bad_shift_is_one_incident(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1), outcome(pkt, 1),
                outcome(pkt, 1)]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertIsNone(rank["promoted_field"])
        self.assertEqual(rank["promotion_basis"],
                         "debounce_single_episode")
        top = rank["fields_ranked"][0]
        self.assertEqual(top["distinct_evidence_days"], 1)
        self.assertFalse(top["debounce_satisfied"])

    def test_two_distinct_days_promote(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1), outcome(pkt, 2)]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        self.assertEqual(rank["promoted_field"], "diagnosis")
        self.assertEqual(rank["promotion_scope"], "global")
        self.assertEqual(
            rank["fields_ranked"][0]["distinct_evidence_days"], 2)

    def test_incumbent_not_demoted_by_debounce_alone(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1), outcome(pkt, 1)]
        rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW,
            currently_promoted="diagnosis")
        self.assertEqual(rank["promoted_field"], "diagnosis")

    def test_bad_min_distinct_days_raises(self):
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking([], now=NOW,
                                     min_distinct_days=0)
        with self.assertRaises(ValueError):
            repeat_ask_field_ranking([], now=NOW,
                                     target_receiver="")


class TestReceiverTargeted(unittest.TestCase):
    def outs(self, pkt):
        return [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="human"),
                outcome(pkt, 1, field=None, channel="type"),
                outcome(pkt, 2, field=None, channel="type")]

    def test_culprit_target_promotes_other_does_not(self):
        _, pkt = packet()
        outs = self.outs(pkt)
        global_rank = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW)
        self.assertIsNone(global_rank["promoted_field"])
        targeted = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW, target_receiver="human")
        self.assertEqual(targeted["promoted_field"], "diagnosis")
        self.assertEqual(targeted["promotion_scope"],
                         "receiver_targeted")
        self.assertEqual(targeted["promotion_basis"],
                         "receiver_targeted_promotion")
        other = repeat_ask_field_ranking(
            outs, slot="iban", now=NOW, target_receiver="type")
        self.assertIsNone(other["promoted_field"])

    def test_packet_whisper_targeted_to_culprit_only(self):
        plan, pkt = packet()
        outs = self.outs(pkt)
        pkt2 = escalation_packet(
            plan, ["impossible_produced"] * 2, outcomes=outs,
            now=NOW, target_receiver="human")
        self.assertEqual(pkt2["promoted_field"], "diagnosis")
        self.assertIn("for human receiver only", pkt2["whisper"])
        pkt3 = escalation_packet(
            plan, ["impossible_produced"] * 2, outcomes=outs,
            now=NOW, target_receiver="type")
        self.assertIsNone(pkt3["promoted_field"])
        self.assertNotIn("check first", pkt3["whisper"])


class TestDecayingClean(unittest.TestCase):
    def test_old_clean_handoffs_cannot_veto_forever(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="human"),
                outcome(pkt, 200, field=None, channel="type"),
                outcome(pkt, 201, field=None, channel="type")]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        top = rank["fields_ranked"][0]
        ev = top["clean_receiver_evidence"]["type"]
        self.assertEqual(ev["clean_handoffs"], 2)  # raw honest
        self.assertLess(ev["effective_clean_handoffs"], 1.0)
        self.assertEqual(top["clean_receivers"], [])
        self.assertFalse(top["receiver_specific"])
        self.assertEqual(rank["promoted_field"], "diagnosis")

    def test_fresh_clean_still_vetoes_globally(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="human"),
                outcome(pkt, 1, field=None, channel="type"),
                outcome(pkt, 2, field=None, channel="type")]
        rank = repeat_ask_field_ranking(outs, slot="iban", now=NOW)
        top = rank["fields_ranked"][0]
        self.assertGreaterEqual(
            top["clean_receiver_evidence"]["type"]
            ["effective_clean_handoffs"], 1.0)
        self.assertTrue(top["receiver_specific"])


class TestToolAndCli(unittest.TestCase):
    def test_tool_and_cli_target_receiver(self):
        _, pkt = packet()
        outs = [outcome(pkt, 1, channel="human"),
                outcome(pkt, 2, channel="human"),
                outcome(pkt, 1, field=None, channel="type"),
                outcome(pkt, 2, field=None, channel="type")]
        out = dispatch("senses_identifier_readback",
                       {"outcomes": outs, "field_ranking": True,
                        "slot": "iban", "now": NOW,
                        "target_receiver": "human"})
        self.assertEqual(out["promotion_scope"],
                         "receiver_targeted")
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/outcomes.json"
            pathlib.Path(path).write_text(json.dumps(outs))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["readback", path,
                               "--field-ranking",
                               "--slot", "iban",
                               "--now", str(NOW),
                               "--target-receiver", "human"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())
                         ["promoted_field"], "diagnosis")


if __name__ == "__main__":
    unittest.main()
