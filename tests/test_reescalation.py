import contextlib, io, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (dispatch, escalation_outcome,
    escalation_packet, learned_starting_budget,
    plan_identifier_readback, readback_next_action,
    reescalation_check)
from siraj_senses.cli import main as cli_main

IBAN = "DE89370400440532013000"

def packet(**kw):
    plan = plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": IBAN,
         "eliminated": ["DE88370400440532013000"]}, stakes="high")
    return escalation_packet(
        plan, ["impossible_produced"] * 2, **kw)

def outcome(channel="type", resolved=True, **kw):
    return escalation_outcome(packet(), channel, resolved, **kw)

class Reescalation(unittest.TestCase):
    def test_wait_inside_window(self):
        # high stakes default window 120s
        out = reescalation_check(packet(), 30,
                                 tried_channels=["keypad"])
        self.assertEqual(out["action"], "wait")
        self.assertEqual(out["remaining_seconds"], 90)
        self.assertIsNone(out["next_channel"])

    def test_ack_stops_even_past_deadline(self):
        out = reescalation_check(packet(), 9999,
                                 acknowledged=True,
                                 tried_channels=["keypad"])
        self.assertEqual(out["action"], "stop_acknowledged")

    def test_past_window_moves_to_next_untried(self):
        out = reescalation_check(packet(), 120,
                                 tried_channels=["keypad"])
        self.assertEqual(out["action"], "reescalate_channel")
        self.assertNotEqual(out["next_channel"], "keypad")
        self.assertIn(out["next_channel"],
                      packet()["channels"])

    def test_never_resends_to_ignoring_owner(self):
        tried = ["keypad", "type"]
        out = reescalation_check(packet(), 500,
                                 tried_channels=tried)
        self.assertNotIn(out["next_channel"], tried)

    def test_channels_exhausted_goes_human_then_terminal(self):
        chans = packet()["channels"]
        out = reescalation_check(packet(), 500,
                                 tried_channels=chans)
        self.assertEqual(out["action"], "reescalate_human")
        out = reescalation_check(
            packet(), 500, tried_channels=chans + ["human"])
        self.assertEqual(out["action"],
                         "terminal_unacknowledged")
        self.assertIsNone(out["next_channel"])

    def test_timeout_override_and_stakes_ladder(self):
        out = reescalation_check(packet(), 10,
                                 tried_channels=["keypad"],
                                 ack_timeout_seconds=5)
        self.assertEqual(out["action"], "reescalate_channel")
        self.assertEqual(out["ack_timeout_seconds"], 5)

    def test_bad_inputs_raise(self):
        for kw in ({"elapsed_seconds": -1,
                    "tried_channels": ["keypad"]},
                   {"elapsed_seconds": 1, "tried_channels": []},
                   {"elapsed_seconds": 1,
                    "tried_channels": ["keypad", "keypad"]},
                   {"elapsed_seconds": 1,
                    "tried_channels": ["smoke_signal"]},
                   {"elapsed_seconds": True,
                    "tried_channels": ["keypad"]}):
            with self.assertRaises(ValueError):
                reescalation_check(packet(), **kw)
        with self.assertRaises(ValueError):
            reescalation_check({"kind": "nope"}, 1,
                               tried_channels=["keypad"])

class LearnedBudget(unittest.TestCase):
    def test_base_budget_without_pattern(self):
        out = learned_starting_budget([outcome()], slot="iban",
                                      scheme="iban")
        self.assertEqual(out["voice_budget"], 2)
        self.assertEqual(out["basis"], "base_budget")

    def test_exhausted_twice_with_wins_skips_voice(self):
        out = learned_starting_budget(
            [outcome(), outcome()], slot="iban", scheme="iban")
        self.assertEqual(out["voice_budget"], 0)
        self.assertEqual(out["start_channel"], "type")
        self.assertEqual(out["basis"], "learned_skip_voice")

    def test_exhausted_twice_no_channel_evidence_budget_one(self):
        outs = [outcome(channel="type", resolved=False),
                outcome(channel="keypad", resolved=False)]
        out = learned_starting_budget(outs, slot="iban",
                                      scheme="iban")
        self.assertEqual(out["voice_budget"], 1)
        self.assertIsNone(out["start_channel"])

    def test_caller_requested_never_counts(self):
        pkt = packet()
        # caller_requested packet: rebuild via trigger
        plan = plan_identifier_readback(
            {"kind": "identifier_checksum_tiebreak",
             "slot": "iban", "scheme": "iban", "survivor": IBAN,
             "eliminated": []}, stakes="high")
        cpkt = escalation_packet(plan, [],
                                 trigger="caller_requested")
        outs = [escalation_outcome(cpkt, "type", True)] * 2
        out = learned_starting_budget(outs, slot="iban",
                                      scheme="iban")
        self.assertEqual(out["voice_budget"], 2)
        self.assertEqual(
            out["budget_exhausted_escalations"], 0)

    def test_unacknowledged_counts_voice_not_channel(self):
        outs = [outcome(acknowledged=False),
                outcome(acknowledged=False)]
        out = learned_starting_budget(outs, slot="iban",
                                      scheme="iban")
        self.assertEqual(out["budget_exhausted_escalations"], 2)
        self.assertEqual(out["voice_budget"], 1)

    def test_other_slot_ignored(self):
        outs = [dict(outcome(), slot="other")] * 2
        out = learned_starting_budget(outs, slot="iban",
                                      scheme="iban")
        self.assertEqual(out["voice_budget"], 2)

    def test_next_action_starts_on_learned_channel(self):
        out = readback_next_action(
            [], outcomes=[outcome(), outcome()],
            slot="iban", scheme="iban")
        self.assertEqual(out["action"], "escalate_channel")
        self.assertEqual(out["channels"][0], "type")
        self.assertIsNone(out["prompt"])

    def test_next_action_reduced_budget_one_retry(self):
        outs = [outcome(resolved=False),
                outcome(channel="keypad", resolved=False)]
        out = readback_next_action(
            ["inconclusive"], outcomes=outs, slot="iban",
            scheme="iban")
        self.assertEqual(out["action"], "escalate_channel")

class Wiring(unittest.TestCase):
    def test_tool_routes(self):
        out = dispatch("senses_identifier_readback",
                       {"packet": packet(),
                        "elapsed_seconds": 500,
                        "tried_channels": ["keypad"]})
        self.assertEqual(out["action"], "reescalate_channel")
        out = dispatch("senses_identifier_readback",
                       {"outcomes": [outcome(), outcome()],
                        "slot": "iban", "scheme": "iban",
                        "starting_budget": True})
        self.assertEqual(out["voice_budget"], 0)
        out = dispatch("senses_identifier_readback",
                       {"packet": packet(),
                        "elapsed_seconds": 500,
                        "tried_channels": []})
        self.assertEqual(out["error"], "bad_readback")

    def test_cli_reescalation_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            f = f"{d}/packet.json"
            pathlib.Path(f).write_text(json.dumps(packet()))
            def run(*argv):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = cli_main(list(argv))
                return code, json.loads(buf.getvalue())
            code, out = run("readback", f, "--elapsed-seconds",
                            "30", "--tried-channels", "keypad")
            self.assertEqual((code, out["action"]), (0, "wait"))
            code, out = run("readback", f, "--elapsed-seconds",
                            "500", "--tried-channels", "keypad")
            self.assertEqual(code, 1)
            self.assertEqual(out["action"], "reescalate_channel")
            code, out = run("readback", f, "--elapsed-seconds",
                            "500", "--tried-channels", "keypad",
                            "--acknowledged")
            self.assertEqual((code, out["action"]),
                             (0, "stop_acknowledged"))

if __name__ == "__main__":
    unittest.main()
