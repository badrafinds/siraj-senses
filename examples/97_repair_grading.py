"""Repair grading: huh? is not who? is not uh-uh.

Repair initiators are graded by specificity
(Dingemanse et al.: open huh?, restricted who?/when?,
restricted offer -- ~92% of initiations across
languages). soft_probe_repair_grading=True prices
that grade during an open probe: open-class a third
of the correction charge (0.0208, huh? may be hearing
trouble), category-specific two thirds (0.0417, it
locates the trouble slot), correction the full
0.0625. Open/category escrow at half like fillers;
continuers and ambiguous yeah/okay charge nothing.
Lookup only, never inferred intent. Default off is
the correction charge exactly. Zero deps:
  python3 examples/97_repair_grading.py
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
      "soft_probe_escrow_content_gate": True}

CASES = [
    ("open huh?, grading on", "huh?", True),
    ("category who?, grading on", "who?", True),
    ("correction uh-uh, grading on", "uh-uh", True),
    ("open huh?, grading off", "huh?", False),
    ("continuer mm-hmm, grading on", "mm-hmm", True),
    ("ambiguous yeah, grading on", "yeah", True)]

for label, token, grading in CASES:
    texts = [(0.15, "A returns"), (0.0, token),
             (0.15, "A returns"), (0.15, "A returns")]
    plan = context_carry_plan(
        hist(texts), soft_probe_correction_charge=True,
        soft_probe_repair_grading=grading, **KW)
    judged = [(e["bank_probe_receipts"],
               e["bank_probe_escrow"],
               e["bank_probe_correction_charge"],
               e["bank_probe_repair_grade"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (receipts, escrow, charge, "
          f"grade) {judged}")
