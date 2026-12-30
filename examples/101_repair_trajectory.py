"""Repair trajectory slope: who? -> huh? is not huh? -> who?.

Escalation priced streak length only, but a repair
sequence has a direction: huh? -> who? (rising
specificity) is cooperative narrowing, trouble being
located; who? -> huh? (falling) is trouble widening
past the located slot -- the repair itself failed.
soft_probe_repair_trajectory=True keeps the escalation
multiplier on rising/flat steps, jumps one step
(x1.5 -> x2) on falling, and pins x2 when a correction
sits on either side of the step. Slope is grade-rank
lookup only, never inferred intent, never below the
escalation price. A continuer preserves the last grade;
a genuine turn clears it. Default off is repair
escalation exactly. Zero deps:
  python3 examples/101_repair_trajectory.py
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
      "soft_probe_repair_grading": True}


CASES = [
    ("huh? -> who? (rising, keeps x1.5)",
     [(0.15, "A returns"), (0.0, "huh?"),
      (0.0, "who?")], True),
    ("who? -> huh? (falling, jumps to x2)",
     [(0.15, "A returns"), (0.0, "who?"),
      (0.0, "huh?")], True),
    ("who? -> huh? trajectory off (escalation x1.5)",
     [(0.15, "A returns"), (0.0, "who?"),
      (0.0, "huh?")], False),
    ("huh? -> huh? (flat)",
     [(0.15, "A returns"), (0.0, "huh?"),
      (0.0, "huh?")], True),
    ("huh? -> uh-uh (correction pins x2)",
     [(0.15, "A returns"), (0.0, "huh?"),
      (0.0, "uh-uh")], True),
    ("who? mm-hmm huh? (continuer keeps grade)",
     [(0.15, "A returns"), (0.0, "who?"),
      (0.0, "mm-hmm"), (0.0, "huh?")], True),
    ("who? genuine turn huh? (slope clears)",
     [(0.15, "A returns"), (0.0, "who?"),
      (0.15, "A returns at length here"),
      (0.0, "huh?")], True)]

for label, texts, trajectory in CASES:
    plan = context_carry_plan(
        hist(texts), soft_probe_repair_escalation=True,
        soft_probe_repair_trajectory=trajectory, **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_grade"],
               e["bank_probe_repair_multiplier"],
               e["bank_probe_repair_slope"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, grade, multiplier, "
          f"slope) {judged}")
