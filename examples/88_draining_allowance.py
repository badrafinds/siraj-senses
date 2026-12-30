"""Draining allowance: padding costs receipts.

Allowance-discounted receipts (example 86) make a
trivial turn add exactly zero -- but banked genuine
receipts survive it, so padding genuine turns with
trivial ones costs only time. soft_probe_drain=True
is true CUSUM recursion S=max(0,S+z-k): the increment
is signed (workload-k)/(1-k), a trivial turn drains
k/(1-k), the ledger floors at 0 (never debt), and
one trivial turn can never void a near-full ledger.
Default off is the allowance rule exactly. Zero deps:
  python3 examples/88_draining_allowance.py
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
      "soft_probe_cumulative": True,
      "soft_probe_allowance": 0.05}

for label, durs, drain in [
        ("genuine, trivial, genuine, genuine, no drain",
         [0.15, 0.0, 0.15, 0.15], False),
        ("same, draining",
         [0.15, 0.0, 0.15, 0.15], True),
        ("two genuine then four trivial, draining",
         [0.15, 0.15, 0.0, 0.0, 0.0, 0.0], True),
        ("trivial first, then three genuine, draining",
         [0.0, 0.15, 0.15, 0.15], True)]:
    plan = context_carry_plan(
        hist(durs), soft_probe_drain=drain, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipts"],
               e["bank_probe_receipt_drained"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, receipts, drained) {judged}")
