"""Candidate-overlap weighted settlement: 1 of 3 is not 3 of 3.

Acceptance evidence is graded, not binary (Roque & Traum
2008, degrees of grounding). The restricted-offer ledger
confirmed a guess when a genuine uptake turn shared any
exact candidate token, so repeating 1 of 3 tokens forgave
the whole escrow. soft_probe_repair_offer_overlap=True
splits settlement by overlap fraction f: f of the held
escrow is forfeited as confirmed, the unconfirmed (1-f)
is collected on the uptake turn. Full overlap confirms
and zero overlap expires uncharged, exactly as the binary
ledger -- no evidence is not failed evidence. Exact
tokens, stopwords excluded, lookup only. Default off is
the offer ledger exactly. Zero deps:
  python3 examples/105_offer_overlap.py
"""

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(texts):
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
    for dur, text in texts:
        h.append({"start": t, "end": t + dur,
                  "speaker": "A", "decision": "accept",
                  "boundary_flip_s": 0.61, "text": text})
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
      "soft_probe_drain": True,
      "soft_probe_escrow": True,
      "soft_probe_escrow_content_gate": True,
      "soft_probe_correction_charge": True,
      "soft_probe_repair_grading": True,
      "soft_probe_repair_escalation": True,
      "soft_probe_repair_trajectory": True,
      "soft_probe_repair_offer": True}


CASES = [
    ("full overlap (confirmed, escrow forfeited)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "yes the red car is here now")], True),
    ("half overlap (half forfeited, half collected)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "yes the car is here now please")], True),
    ("third overlap (two thirds collected)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the car is here now please")], True),
    ("zero overlap (expires uncharged)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "completely different words entirely")], True),
    ("huh? next (collection unchanged at x2 falling)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.0, "huh?")], True),
    ("overlap off (binary ledger: half confirms all)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "yes the car is here now please")], False)]

for label, texts, overlap in CASES:
    plan = context_carry_plan(
        hist(texts),
        soft_probe_repair_offer_overlap=overlap, **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_settled"],
               e["bank_probe_repair_offer_overlap"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, settlement, settled, "
          f"overlap) {judged}")
