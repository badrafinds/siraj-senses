"""Cumulative probe receipts: small turns add up.

The quarter-workload floor is a cliff: repeated
0.15-workload solid probe turns earn nothing forever,
though together they exercised more than one 0.25
turn. With soft_probe_cumulative=True the fractions
sum in a decayed per-speaker ledger (half-life
speaker_return_max_gap_s/2) and credit is paid once
the sum crosses the floor. Stale receipts decay away.
Default off is the cliff exactly. Zero deps:
  python3 examples/82_cumulative_probe_receipts.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(durs, gap=2.0):
    h = [{"start": 0, "end": 2, "speaker": "A",
          "decision": "accept", "boundary_flip_s": 0.4,
          "text": "old stronger tail"},
         {"start": 2.3, "end": 4, "speaker": "B",
          "decision": "accept", "text": "B"},
         {"start": 28, "end": 30, "speaker": "A",
          "decision": "accept", "boundary_flip_s": 0.14,
          "text": "weak challenger tail"},
         {"start": 30.3, "end": 32, "speaker": "B",
          "decision": "accept", "text": "B again"}]
    t = 32.3
    for dur in durs:
        h.append({"start": t, "end": t + dur,
                  "speaker": "A", "decision": "accept",
                  "boundary_flip_s": 0.61,
                  "text": "A returns"})
        t += dur + gap
        h.append({"start": t, "end": t + 1.7,
                  "speaker": "B", "decision": "accept",
                  "text": "B"})
        t += 2.0
    return h

KW = {"soft_flap_penalty": 0.25, "soft_reuse_split": True,
      "soft_probe_credit": True,
      "soft_probe_workload": True}

for label, h, cum in [
        ("two 0.15 turns, cumulative off",
         hist([0.15, 0.15]), False),
        ("two 0.15 turns, cumulative on",
         hist([0.15, 0.15]), True),
        ("two 0.15 turns 60s apart, on",
         hist([0.15, 0.15], gap=60.0), True)]:
    plan = context_carry_plan(
        h, soft_probe_cumulative=cum, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipts"]) for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, receipts) {judged}")
