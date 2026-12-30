"""Repair escalation: huh? huh? huh? is not huh?.

Grades were priced per turn in isolation, but a second
repair initiator after an unanswered first says the
trouble survived a repair attempt -- multiple-repair
sequences escalate in specificity (Griffiths et al.
2015). soft_probe_repair_escalation=True charges
consecutive graded initiators inside one open probe
grade x min(2, 1 + 0.5*(n-1)): huh? pays 0.021, then
0.031, then 0.042 and holds; who? reaches the full
correction rate on its second; uh-uh stacks into the
0.25 flap cap with the actual added reported. A
continuer between initiators neither resets nor
escalates; a genuine workload-bearing turn resets.
Default off is repair grading exactly. Zero deps:
  python3 examples/99_repair_escalation.py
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
    ("huh? x4, escalation on",
     [(0.15, "A returns")] + [(0.0, "huh?")] * 4, True),
    ("huh? x3, escalation off",
     [(0.15, "A returns")] + [(0.0, "huh?")] * 3, False),
    ("who? x2, escalation on",
     [(0.15, "A returns")] + [(0.0, "who?")] * 2, True),
    ("huh? mm-hmm huh? (continuer holds streak)",
     [(0.15, "A returns"), (0.0, "huh?"),
      (0.0, "mm-hmm"), (0.0, "huh?")], True),
    ("huh? genuine turn huh? (streak resets)",
     [(0.15, "A returns"), (0.0, "huh?"),
      (0.15, "A returns at length here"),
      (0.0, "huh?")], True),
    ("uh-uh x3 into the cap",
     [(0.15, "A returns")] + [(0.0, "uh-uh")] * 3, True)]

for label, texts, escalation in CASES:
    plan = context_carry_plan(
        hist(texts),
        soft_probe_repair_escalation=escalation, **KW)
    judged = [(e["bank_probe_correction_charge"],
               e["bank_probe_repair_grade"],
               e["bank_probe_repair_streak"],
               e["bank_probe_repair_multiplier"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (charge, grade, streak, "
          f"multiplier) {judged}")
