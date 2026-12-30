"""Escrowed drain: a backchannel is not padding.

Draining allowance (example 88) makes a trivial turn
drain banked probe receipts -- but a trivial turn
between genuine ones is often a backchannel ("mm-hm"),
a continuer that does not claim the floor, not an
attack. soft_probe_escrow=True holds the drained
amount for exactly one evaluated turn: a genuine next
turn gets it back decayed by the gap, a trivial next
turn forfeits it and the new drain applies on top.
Alternating genuine/trivial costs only decay;
sustained padding still eats the ledger. Default off
is the draining rule exactly. Zero deps:
  python3 examples/90_escrowed_drain.py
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
      "soft_probe_allowance": 0.05,
      "soft_probe_drain": True}

for label, durs, escrow in [
        ("genuine, trivial, genuine, genuine, draining",
         [0.15, 0.0, 0.15, 0.15], False),
        ("same, escrowed (backchannel forgiven)",
         [0.15, 0.0, 0.15, 0.15], True),
        ("two genuine then four trivial, escrowed",
         [0.15, 0.15, 0.0, 0.0, 0.0, 0.0], True),
        ("trivial first, then three genuine, escrowed",
         [0.0, 0.15, 0.15, 0.15], True)]:
    plan = context_carry_plan(
        hist(durs), soft_probe_escrow=escrow, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipts"],
               e["bank_probe_escrow"],
               e["bank_probe_escrow_returned"],
               e["bank_probe_escrow_forfeited"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, receipts, escrow, "
          f"returned, forfeited) {judged}")
