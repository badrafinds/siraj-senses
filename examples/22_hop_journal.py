"""Hop journal + total-wait cap + half-open voice probe.

Ack windows stop being defaults: each hop journals its measured
ack latency, the window becomes the p90 of those latencies
(unacknowledged hops are censored, never averaged at the cutoff),
per-hop windows shrink to fit the caller's total patience, and a
learned voice-skip that resolves clean twice earns one voice
probe back -- a learned skip must not be permanent.
Zero dependencies:  python3 examples/22_hop_journal.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (escalation_outcome, escalation_packet,
                          escalation_wait_plan, learned_ack_window,
                          learned_starting_budget,
                          plan_identifier_readback,
                          reescalation_check)

plan = plan_identifier_readback(
    {"kind": "identifier_checksum_tiebreak", "slot": "iban",
     "scheme": "iban", "survivor": "DE89370400440532013000",
     "eliminated": ["DE88370400440532013000"]}, stakes="normal")
packet = escalation_packet(plan, ["impossible_produced"] * 2)

hops = [escalation_outcome(packet, "type", True,
                           ack_latency_seconds=x, hop=1)
        for x in (20, 25, 30, 35, 40, 90)]
w = learned_ack_window(hops, channel="type")
print("learned ack window:", w["ack_window_seconds"], "s | basis:",
      w["basis"], "| samples:", w["samples"])
wait = escalation_wait_plan(packet, outcomes=hops,
                            total_wait_seconds=400)
print("wait plan fits 400s:", wait["fits_total_wait"],
      "| planned:", wait["planned_total_seconds"], "s | hops:",
      [(h["channel"], h["ack_window_seconds"]) for h in wait["hops"]])
late = reescalation_check(packet, 10, tried_channels=["type"],
                          total_elapsed_seconds=1200)
print("total patience spent:", late["action"])

skip = escalation_packet(plan, [], trigger="learned_skip_voice")
rows = hops[:2] + [escalation_outcome(skip, "type", True)] * 2
b = learned_starting_budget(rows, slot="iban")
print("after 2 clean skips: voice budget", b["voice_budget"],
      "| basis:", b["basis"], "| probe:", b["voice_probe"])
