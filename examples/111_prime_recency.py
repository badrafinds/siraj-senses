"""Prime-recency gradient: priming decays, it does not switch off.

Priming was binary one-turn-back, but the lexical boost
decays with lag while abstract priming persists (Branigan
et al. 2008; Rodd et al. 2016: word-meaning priming decays
very rapidly), so a token two or three turns back is primed
weaker, not unprimed.
soft_probe_repair_offer_overlap_prime_recency=True weights
a candidate token last seen d turns before the offer by
1 - 0.5**d (4-turn lookback, nearest only, lookup only):
d=1 is priming exactly, the discount fades smoothly, and
past the window rarity alone prices the old mention.
Default off is priming exactly. Zero deps:
  python3 examples/111_prime_recency.py
"""

import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(texts, prime=None, dist=1):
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
      "soft_probe_repair_offer_overlap_priming": True}

U = "yes the car is here now please"
CASES = [
    ("car primed 1 turn back (priming exactly, f_w 0.143)",
     U, "the car outside", 1, True),
    ("car primed 2 turns back (x0.75, f_w 0.2)",
     U, "the car outside", 2, True),
    ("car primed 3 turns back (x0.875, f_w 0.226)",
     U, "the car outside", 3, True),
    ("car primed 5 turns back (past window, rarity 0.25)",
     U, "the car outside", 5, True),
    ("2 turns back, recency off (priming cliff, f_w 0.25)",
     U, "the car outside", 2, False),
    ("no prime (rarity exactly, f_w 1/3)",
     U, None, 1, True),
    ("all primed 2 back (uniform, cancels, f_w 1/3)",
     U, "the big red car outside", 2, True)]

for label, uptake, prime, dist, recency in CASES:
    texts = [(0.15, "A returns"),
             (0.0, "you mean the big red car?"),
             (0.15, uptake)]
    plan = context_carry_plan(
        hist(texts, prime, dist),
        soft_probe_repair_offer_overlap_prime_recency=recency,
        **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_offer_settlement"],
               e["bank_probe_repair_offer_overlap"],
               e["bank_probe_repair_offer_overlap_weighted"],
               e["bank_probe_repair_offer_primed"],
               e["bank_probe_repair_offer_prime_distances"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, settlement, f, f_w, "
          f"primed, distances) {judged}")
