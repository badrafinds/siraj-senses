"""Restricted-offer ledger: "you mean X?" risks a guess.

The most specific repair initiator proposes a candidate
understanding and invites confirmation -- charging it
like a category request punishes the most helpful move.
soft_probe_repair_offer=True charges an offer ("you
mean" / "do you mean" prefix only, lookup, never
inferred intent) the open rate now and holds the
difference to the category rate in escrow. Uptake
settles it: a genuine turn sharing an exact token with
the candidate confirms it (escrow forfeited, never
charged); a following initiator collects the escrow at
its slope-adjusted multiplier; a continuer is no
evidence either way; no uptake expires it uncharged --
silence is never billed. Default off is repair
trajectory exactly. Zero deps:
  python3 examples/103_repair_offer.py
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
      "soft_probe_repair_trajectory": True}


CASES = [
    ("offer only (open rate, difference held)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?")], True),
    ("confirmed (escrow forfeited, never charged)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "yes the red car is here now")], True),
    ("no uptake (expires uncharged)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.15, "completely different words entirely")], True),
    ("huh? next (escrow collected at x2 falling)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.0, "huh?")], True),
    ("continuer then confirm (no evidence, then yes)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.0, "mm-hmm"),
      (0.15, "the red car yes indeed")], True),
    ("second offer (collects first, holds its own)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.0, "you mean the blue car?")], True),
    ("offer off (trajectory exactly, no grade)",
     [(0.15, "A returns"),
      (0.0, "you mean the red car?"),
      (0.0, "huh?")], False)]

for label, texts, offer in CASES:
    plan = context_carry_plan(
        hist(texts), soft_probe_repair_offer=offer, **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_grade"],
               e["bank_probe_repair_offer_escrow"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_settled"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, grade, escrow, "
          f"settlement, settled) {judged}")
