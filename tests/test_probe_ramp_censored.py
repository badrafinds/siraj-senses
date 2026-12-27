import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          learned_ack_window,
                          learned_starting_budget,
                          plan_identifier_readback)
from siraj_senses.tools import dispatch

DAY = 86400
def packet(trigger="budget_exhausted"):
    plan = plan_identifier_readback(
        {"kind": "identifier_checksum_tiebreak", "slot": "iban",
         "scheme": "iban", "survivor": "DE89370400440532013000",
         "eliminated": ["DE88370400440532013000"]})
    hist = ["impossible_produced"] * 2 \
        if trigger == "budget_exhausted" else []
    return escalation_packet(plan, hist, trigger=trigger)

def out(latency=None, acked=True, ts=None, trigger=None):
    o = escalation_outcome(packet(), "type", acked,
                           acknowledged=acked,
                           ack_latency_seconds=latency, ts=ts)
    if trigger: o["trigger"] = trigger
    return o

class ProbeRamp(unittest.TestCase):
    def rows(self, cleans):
        return [out(), out()] + \
            [out(trigger="learned_skip_voice")] * cleans
    def test_ramp_one_try_per_clean_pair(self):
        for cleans, budget in ((2,1),(3,1),(4,2),(6,2)):
            b = learned_starting_budget(self.rows(cleans),
                                        slot="iban")
            self.assertEqual(
                (b["voice_budget"], b["probe_ramp_level"]),
                (budget, budget), cleans)
    def test_ramp_never_slams_to_larger_base(self):
        b = learned_starting_budget(self.rows(2), slot="iban",
                                    base_budget=5)
        self.assertEqual(b["voice_budget"], 1)  # not 5
        b = learned_starting_budget(self.rows(8), slot="iban",
                                    base_budget=5)
        self.assertEqual(b["voice_budget"], 4)
        b = learned_starting_budget(self.rows(20), slot="iban",
                                    base_budget=5)
        self.assertEqual(b["voice_budget"], 5)  # capped at base

class AckDecay(unittest.TestCase):
    def test_recent_slow_outweighs_ancient_fast(self):
        now = 100 * DAY
        rows = [out(latency=10, ts=now - 60*DAY)] * 9 + \
               [out(latency=200, ts=now)]
        w = learned_ack_window(rows, now=now)
        # unweighted p90 = 10 (9/10 fast); decayed fast weight
        # 9*0.25=2.25 vs recent 1.0 -> weighted p90 = 200
        self.assertEqual(w["unweighted_p90_seconds"], 10)
        self.assertEqual(w["p90_seconds"], 200)
        self.assertEqual(w["ack_window_seconds"], 200)
    def test_stale_samples_default_named(self):
        now = 100 * DAY
        rows = [out(latency=10, ts=now - 120*DAY)] * 6
        w = learned_ack_window(rows, now=now)
        self.assertEqual((w["basis"], w["ack_window_seconds"]),
                         ("default_stale_samples", 300))
        self.assertLess(w["effective_samples"], 2.5)
    def test_undated_weigh_one_and_counted(self):
        w = learned_ack_window([out(latency=50)] * 6)
        self.assertEqual((w["undated_samples"],
                          w["effective_samples"],
                          w["effective_sample_size"]), (6, 6.0, 6.0))
    def test_future_ts_raises(self):
        with self.assertRaises(ValueError):
            learned_ack_window([out(latency=10, ts=200*DAY)]*6,
                               now=100*DAY)
    def test_bad_half_life_raises(self):
        with self.assertRaises(ValueError):
            learned_ack_window([out(latency=10)]*6,
                               half_life_days=0)

class CensoredBound(unittest.TestCase):
    def test_censoring_at_tail_floors_window(self):
        rows = [out(latency=50)]*9 + \
               [out(acked=False), out(acked=False)]
        w = learned_ack_window(rows)  # 2/11 = 18% censored
        self.assertTrue(w["censored_p90_unbounded"])
        self.assertTrue(w["window_too_short"])
        self.assertEqual(w["basis"],
                         "learned_p90_censored_floor")
        self.assertEqual(w["ack_window_seconds"], 300)
        self.assertEqual(w["p90_seconds"], 50)  # lower bound kept
    def test_one_censored_cold_start_not_verdict(self):
        rows = [out(latency=50)]*5 + [out(acked=False)]
        w = learned_ack_window(rows)
        self.assertFalse(w["window_too_short"])
        self.assertEqual(w["ack_window_seconds"], 50)
        self.assertAlmostEqual(w["censoring_rate"], 1/6, places=4)
    def test_low_censoring_learns_normally(self):
        rows = [out(latency=50)]*20 + [out(acked=False)]
        w = learned_ack_window(rows)  # 1/21 < 10%
        self.assertEqual((w["basis"], w["ack_window_seconds"]),
                         ("learned_p90", 50))
    def test_tool_route_now(self):
        now = 100 * DAY
        rows = [out(latency=10, ts=now - 120*DAY)] * 6
        w = dispatch("senses_identifier_readback",
                     {"outcomes": rows, "ack_window": True,
                      "now": now})
        self.assertEqual(w["basis"], "default_stale_samples")

if __name__ == "__main__":
    unittest.main()
