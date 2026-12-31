"""Priming-echo discount: an echo is not acceptance.

Rarity counts all prior turns equally, but a candidate
token in the turn immediately before the offer was just
primed -- speakers re-use a partner's recent words
largely automatically (Pickering & Garrod 2004;
Branigan et al. 2011, stronger toward a computer), so
repeating it may echo the prime, not accept the guess.
soft_probe_repair_offer_overlap_priming=True halves
such tokens' rarity weight (before the cap, one turn
back, lookup only); unprimed repeats credit more, a
uniformly primed candidate cancels out, and no prime
is rarity exactly. Default off is rarity exactly.
Zero deps:
  python3 examples/109_offer_overlap_priming.py
"""

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(texts, prime=None):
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
    if prime is not None:
        # The turn immediately before the offer (2nd A
        # text) is the prime the offer echoes.
        offer = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][3]
        h[offer - 1]["text"] = prime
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
      "soft_probe_repair_offer": True,
      "soft_probe_repair_offer_overlap": True,
      "soft_probe_repair_offer_overlap_rarity": True}

CASES = [
    ("car primed, repeat car (echo, f_w 0.143)",
     "yes the car is here now please", "the car outside", True),
    ("car primed, repeat unprimed red (f_w 0.429)",
     "yes the red is here now please", "the car outside", True),
    ("car primed, priming off (rarity f_w 0.25)",
     "yes the car is here now please", "the car outside", False),
    ("no prime (rarity exactly, f_w 1/3)",
     "yes the car is here now please", None, True),
    ("all primed (uniform, cancels, f_w 1/3)",
     "yes the car is here now please",
     "the big red car outside", True),
    ("full overlap (confirmed)",
     "yes the big red car is here", "the car outside", True),
    ("zero overlap (expires uncharged)",
     "completely different words entirely",
     "the car outside", True)]

for label, uptake, prime, priming in CASES:
    texts = [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, uptake)]
    plan = context_carry_plan(
        hist(texts, prime),
        soft_probe_repair_offer_overlap_priming=priming,
        **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_overlap"],
               e["bank_probe_repair_offer_overlap_weighted"],
               e["bank_probe_repair_offer_primed"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, settlement, f, f_w, "
          f"primed) {judged}")
