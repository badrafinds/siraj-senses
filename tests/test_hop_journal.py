import pathlib, sqlite3, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          escalation_wait_plan,
                          learned_ack_window,
                          learned_starting_budget,
                          plan_identifier_readback,
                          reescalation_check)
from siraj_senses.journal import EventJournal
from siraj_senses.tools import dispatch

def packet(stakes="normal", trigger="budget_exhausted"):
    plan = plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": "DE89370400440532013000",
         "eliminated": ["DE88370400440532013000"]}, stakes=stakes)
    hist = ["impossible_produced"] * 2 \
        if trigger == "budget_exhausted" else []
    return escalation_packet(plan, hist, trigger=trigger)

def out(channel="type", resolved=True, acked=True, latency=None,
        hop=1, trigger=None, repeat=()):
    o = escalation_outcome(packet(), channel, resolved,
                           acknowledged=acked, repeat_asked=repeat,
                           ack_latency_seconds=latency, hop=hop)
    if trigger: o["trigger"] = trigger
    return o

class HopJournal(unittest.TestCase):
    def test_latency_and_hop_recorded(self):
        o = out(latency=42, hop=2)
        self.assertEqual((o["ack_latency_seconds"], o["hop"]), (42, 2))
    def test_unacked_latency_raises_censored(self):
        with self.assertRaises(ValueError):
            out(acked=False, resolved=False, latency=300)
    def test_bad_hop_and_latency_raise(self):
        for kw in ({"hop": 0}, {"hop": True}, {"latency": -1},
                   {"latency": float("inf")}):
            with self.assertRaises(ValueError): out(**kw)
    def test_journal_roundtrip_and_migration(self):
        with tempfile.TemporaryDirectory() as d:
            db = f"{d}/j.db"
            # pre-hop schema journal migrates in place
            c = sqlite3.connect(db); c.execute(
                "CREATE TABLE escalations(rowid INTEGER PRIMARY KEY"
                " AUTOINCREMENT, slot TEXT, scheme TEXT, channel TEXT"
                " NOT NULL, resolved INTEGER NOT NULL,"
                " acknowledged INTEGER NOT NULL, repeat_asked TEXT"
                " NOT NULL DEFAULT '[]', avoidable_repeat_count"
                " INTEGER NOT NULL DEFAULT 0, diagnosis TEXT,"
                " trigger TEXT, ts REAL NOT NULL)")
            c.execute("INSERT INTO escalations(slot,channel,resolved,"
                      "acknowledged,ts) VALUES('iban','type',1,1,1)")
            c.commit(); c.close()
            j = EventJournal(db)
            j.record_escalation(out(latency=42, hop=2))
            rows = j.escalations(); j.close()
            self.assertIsNone(rows[0]["ack_latency_seconds"])
            self.assertEqual(rows[0]["hop"], 1)
            self.assertEqual(
                (rows[1]["ack_latency_seconds"], rows[1]["hop"]),
                (42, 2))

class LearnedWindow(unittest.TestCase):
    def test_insufficient_samples_default_named(self):
        w = learned_ack_window([out(latency=10)] * 3)
        self.assertEqual((w["ack_window_seconds"], w["basis"]),
                         (300, "default_insufficient_samples"))
    def test_p90_not_mean(self):
        lat = [10]*8 + [100, 200]  # mean 38, p90 100
        w = learned_ack_window([out(latency=x) for x in lat])
        self.assertEqual((w["p90_seconds"], w["basis"]),
                         (100, "learned_p90"))
    def test_clamped_both_ends(self):
        fast = learned_ack_window([out(latency=1)]*6)
        slow = learned_ack_window([out(latency=9999)]*6)
        self.assertEqual(fast["ack_window_seconds"], 15)
        self.assertEqual(slow["ack_window_seconds"], 600)
    def test_censored_and_missing_counted_not_averaged(self):
        rows = [out(latency=50)]*5 + [out()] + \
            [out(acked=False, resolved=False)]
        w = learned_ack_window(rows)
        self.assertEqual((w["samples"],
                          w["censored_unacknowledged"],
                          w["acknowledged_without_latency"]),
                         (5, 1, 1))
        self.assertEqual(w["ack_window_seconds"], 50)
    def test_channel_slice_and_bad_stakes(self):
        rows = [out(latency=50)]*5 + [out("show", latency=9)]*5
        self.assertEqual(learned_ack_window(
            rows, channel="show")["ack_window_seconds"], 15)
        with self.assertRaises(ValueError):
            learned_ack_window(rows, stakes="urgent")

class WaitPlanAndCap(unittest.TestCase):
    def test_plan_fits_and_shrinks(self):
        plan = escalation_wait_plan(packet(), total_wait_seconds=400)
        self.assertTrue(plan["fits_total_wait"])
        self.assertTrue(plan["windows_shrunk_to_fit"])
        self.assertLessEqual(plan["planned_total_seconds"], 400)
        self.assertEqual(len(plan["hops"]), 4)
    def test_cap_below_floor_raises(self):
        with self.assertRaises(ValueError):
            escalation_wait_plan(packet(), total_wait_seconds=30)
    def test_total_cap_terminal_even_with_channels_left(self):
        r = reescalation_check(packet(), 10, tried_channels=["type"],
                               total_elapsed_seconds=1200)
        self.assertEqual(r["action"],
                         "terminal_total_wait_exceeded")
    def test_later_hop_window_shrinks_to_remaining_total(self):
        r = reescalation_check(packet(), 100,
                               tried_channels=["type", "show"],
                               total_elapsed_seconds=1150)
        self.assertEqual(r["effective_window_seconds"], 50)
        self.assertEqual(r["action"], "reescalate_channel")
    def test_ack_beats_total_cap(self):
        r = reescalation_check(packet(), 10, acknowledged=True,
                               tried_channels=["type"],
                               total_elapsed_seconds=9999)
        self.assertEqual(r["action"], "stop_acknowledged")
    def test_total_before_hop_raises(self):
        with self.assertRaises(ValueError):
            reescalation_check(packet(), 100,
                               tried_channels=["type"],
                               total_elapsed_seconds=50)
    def test_learned_window_used_in_check(self):
        rows = [out(latency=40)]*6
        r = reescalation_check(packet(), 50, tried_channels=["type"],
                               outcomes=rows)
        self.assertEqual((r["ack_timeout_seconds"],
                          r["ack_window_basis"], r["action"]),
                         (40, "learned_p90", "reescalate_channel"))

class RecoveryProbe(unittest.TestCase):
    def base(self):
        return [out(), out()]  # 2 exhausted, type proven
    def test_skip_without_clean_streak(self):
        b = learned_starting_budget(self.base(), slot="iban")
        self.assertEqual((b["voice_budget"], b["voice_probe"]),
                         (0, False))
    def test_two_clean_skips_earn_one_probe(self):
        rows = self.base() + [out(trigger="learned_skip_voice")]*2
        b = learned_starting_budget(rows, slot="iban")
        self.assertEqual((b["voice_budget"], b["basis"],
                          b["voice_probe"], b["clean_learned_skips"]),
                         (1, "half_open_voice_probe", True, 2))
    def test_one_clean_skip_not_enough(self):
        rows = self.base() + [out(trigger="learned_skip_voice")]
        self.assertEqual(learned_starting_budget(
            rows, slot="iban")["voice_budget"], 0)
    def test_failed_probe_reopens_skip(self):
        rows = self.base() + [out(trigger="learned_skip_voice")]*2 \
            + [out()]  # probe failed, exhausted again
        b = learned_starting_budget(rows, slot="iban")
        self.assertEqual((b["voice_budget"], b["voice_probe"]),
                         (0, False))
    def test_repeat_ask_breaks_clean_streak(self):
        rows = self.base() + [out(trigger="learned_skip_voice"),
            out(trigger="learned_skip_voice", repeat=["diagnosis"])]
        self.assertEqual(learned_starting_budget(
            rows, slot="iban")["voice_budget"], 0)
    def test_learned_skip_packet_trigger(self):
        p = packet(trigger="learned_skip_voice")
        self.assertEqual(p["trigger"], "learned_skip_voice")
    def test_tool_routes(self):
        rows = [out(latency=40)]*6
        w = dispatch("senses_identifier_readback",
                     {"outcomes": rows, "ack_window": True,
                      "channel": "type"})
        self.assertEqual(w["basis"], "learned_p90")
        plan = dispatch("senses_identifier_readback",
                        {"packet": packet(), "wait_plan": True,
                         "outcomes": rows,
                         "total_wait_seconds": 200})
        self.assertTrue(plan["fits_total_wait"])

if __name__ == "__main__":
    unittest.main()
