"""Allowance-discounted receipts: slicing earns zero.

Cumulative probe receipts sum workload fractions, so
twelve 0.05-workload turns cross the quarter floor
though each exercised almost nothing. With
soft_probe_allowance=0.05 (CUSUM's reference value k)
each receipt adds max(0, workload-k)/(1-k): turns at
or below k add exactly zero even in bulk, genuine
0.15 turns still accumulate (0.105 each), and a full
turn stays worth exactly 1.0. Default 0.0 is the
plain cumulative sum. Zero deps:
  python3 examples/86_allowance_discounted_receipts.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(durs):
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
        t += dur + 2.0
        h.append({"start": t, "end": t + 1.7,
                  "speaker": "B", "decision": "accept",
                  "text": "B"})
        t += 2.0
    return h

KW = {"soft_flap_penalty": 0.25, "soft_reuse_split": True,
      "soft_probe_credit": True,
      "soft_probe_workload": True,
      "soft_probe_cumulative": True}

for label, durs, k in [
        ("twelve 0.05 turns, allowance 0",
         [0.05] * 12, 0.0),
        ("twelve 0.05 turns, allowance 0.05",
         [0.05] * 12, 0.05),
        ("three 0.15 turns, allowance 0.05",
         [0.15] * 3, 0.05),
        ("one full turn, allowance 0.05",
         [1.0], 0.05)]:
    plan = context_carry_plan(
        hist(durs), soft_probe_allowance=k, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipt_added"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, added) {judged}")
