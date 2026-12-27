"""Probe ramp + decay-weighted ack p90 + censored bound.

Recovery ramps: each clean pair earns ONE voice try back, never
0 -> full base on two proofs. Ack windows decay: last quarter's
fast acks cannot shrink today's window (weighted p90, stale
samples fall back to the default, named). And when >=10% of
hops never acknowledge, the true p90 is right-censored beyond
the expired windows -- the acked p90 is only a lower bound, the
window is named too short and never shrinks below default.
Zero dependencies:  python3 examples/25_probe_ramp_censored.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          learned_ack_window,
                          learned_starting_budget,
                          plan_identifier_readback)

DAY = 86400
plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": "DE89370400440532013000",
     "eliminated": ["DE88370400440532013000"]})
packet = escalation_packet(plan, ["impossible_produced"] * 2)
skip = escalation_packet(plan, [], trigger="learned_skip_voice")

for cleans in (2, 4):
    rows = [escalation_outcome(packet, "type", True)] * 2 + \
        [escalation_outcome(skip, "type", True)] * cleans
    b = learned_starting_budget(rows, slot="iban", base_budget=5)
    print(f"{cleans} clean skips, base 5: voice budget",
          b["voice_budget"], "| ramp level", b["probe_ramp_level"])

now = 100 * DAY
rows = [escalation_outcome(packet, "type", True,
                           ack_latency_seconds=10,
                           ts=now - 60 * DAY)] * 9 + \
       [escalation_outcome(packet, "type", True,
                           ack_latency_seconds=200, ts=now)]
w = learned_ack_window(rows, now=now)
print("ancient-fast + recent-slow: unweighted p90",
      w["unweighted_p90_seconds"], "s | decay-weighted p90",
      w["p90_seconds"], "s | window", w["ack_window_seconds"], "s")

rows = [escalation_outcome(packet, "type", True,
                           ack_latency_seconds=50)] * 9 + \
       [escalation_outcome(packet, "type", False,
                           acknowledged=False)] * 2
w = learned_ack_window(rows)
print("2/11 hops never acked: censoring rate",
      w["censoring_rate"], "| window too short",
      w["window_too_short"], "| window floored at",
      w["ack_window_seconds"], "s | basis", w["basis"])
