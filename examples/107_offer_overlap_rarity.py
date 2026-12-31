"""Rarity-weighted overlap: a rare repeat proves more.

Repeating a rare candidate token is stronger acceptance
evidence than repeating a common one -- chance overlap
explains the common repeat, not the rare one (the IDF
insight: rare terms are the discriminative ones).
soft_probe_repair_offer_overlap_rarity=True weights each
candidate token w = 1/(1+count in prior turns), capped
at half the candidate weight, and splits settlement by
the weighted fraction f_w instead of f. Young history =
uniform weights = f exactly. Default off is overlap
settlement exactly. Zero deps:
  python3 examples/107_offer_overlap_rarity.py
"""

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(texts, seed=None):
    h = [{"start": 0, "end": 2, "speaker": "A",
          "decision": "accept", "boundary_flip_s": 0.4,
          "text": seed or "old stronger tail"},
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



CAR_SEED = " ".join(f"car number{i} parked"
                    for i in range(8))
CASES = [
    ("young history, repeat car (f_w = f = 1/3)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the car is here now please")],
     None, True),
    ("car common in prior turns, repeat car (f_w 0.091)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the car is here now please")],
     CAR_SEED, True),
    ("car common, repeat rare red (f_w 0.455)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the red is here now please")],
     CAR_SEED, True),
    ("full overlap (confirmed)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the big red car is here")],
     CAR_SEED, True),
    ("zero overlap (expires uncharged)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "completely different words entirely")],
     CAR_SEED, True),
    ("rarity off (plain overlap, f = 1/3)",
     [(0.15, "A returns"),
      (0.0, "you mean the big red car?"),
      (0.15, "yes the car is here now please")],
     CAR_SEED, False)]

for label, texts, seed, rarity in CASES:
    plan = context_carry_plan(
        hist(texts, seed),
        soft_probe_repair_offer_overlap=True,
        soft_probe_repair_offer_overlap_rarity=rarity, **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_overlap"],
               e["bank_probe_repair_offer_overlap_weighted"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, settlement, f, f_w) "
          f"{judged}")
