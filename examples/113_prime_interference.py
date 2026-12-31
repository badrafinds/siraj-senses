"""Interference-weighted recency: lag is material, not turns.

The prime-recency gradient counted turns, but an unrelated
intervening item disrupts priming and the effect is
semantic, not passage of time (Deacon et al. 2004
intervening-item paradigm; Masson 1988), so a two-word
continuer and a forty-word turn between prime and offer
decay the prime very differently yet both priced d=2.
soft_probe_repair_offer_overlap_prime_interference=True
prices effective distance d_eff = d + intervening_words/20
capped at d+1 (never crossing the next integer's price),
multiplier 1 - 0.5**d_eff, intervening words reported
beside the distances. d=1 has no intervening turn and is
recency exactly. Default off is recency exactly. Zero deps:
  python3 examples/113_prime_interference.py
"""

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(texts, prime=None, dist=1, filler_words=None):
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
        offer = [i for i, x in enumerate(h)
                 if x["speaker"] == "A"][3]
        h[offer - dist]["text"] = prime
        if filler_words is not None:
            h[offer - 1]["text"] = " ".join(
                f"filler{i}" for i in range(filler_words))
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
      "soft_probe_repair_offer_overlap_rarity": True,
      "soft_probe_repair_offer_overlap_priming": True,
      "soft_probe_repair_offer_overlap_prime_recency": True}

U = "yes the car is here now please"
CASES = [
    ("car primed 1 turn back (recency exactly, f_w 0.143)",
     U, "the car outside", 1, None, True),
    ("car 2 back, 1 intervening word (f_w 0.202)",
     U, "the car outside", 2, None, True),
    ("car 2 back, 20 intervening words (cap, f_w 0.226)",
     U, "the car outside", 2, 20, True),
    ("car 2 back, 100 intervening words (capped, 0.226)",
     U, "the car outside", 2, 100, True),
    ("car 2 back, interference off (recency, f_w 0.2)",
     U, "the car outside", 2, 20, False),
    ("no prime (rarity exactly, f_w 1/3)",
     U, None, 1, None, True),
    ("all primed 2 back, short filler (cancels, f_w 1/3)",
     U, "the big red car outside", 2, None, True)]

for label, uptake, prime, dist, filler, interference in CASES:
    texts = [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, uptake)]
    plan = context_carry_plan(
        hist(texts, prime, dist, filler),
        soft_probe_repair_offer_overlap_prime_interference=interference,
        **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_overlap"],
               e["bank_probe_repair_offer_overlap_weighted"],
               e["bank_probe_repair_offer_primed"],
               e["bank_probe_repair_offer_prime_distances"],
               e["bank_probe_repair_offer_prime_interference"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, settlement, f, f_w, "
          f"primed, distances, interference) {judged}")
