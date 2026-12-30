"""Correction charge: "uh-uh" is evidence, not silence.

Escrow content gate (example 92) makes a correction
drain permanently, but that only treats it like a
trivial turn that earned nothing. Conversation
analysis calls it other-initiated repair: it suspends
the sequence and demands a fix. soft_probe_correction_
charge=True also adds 0.0625 (a quarter of the 0.25
flap cap) to the probe component of the flap score
when a correction lands during an open probe, so
probe-success halving must earn past the correction
too and repeated corrections stack to the cap. A
correction outside an open probe charges nothing,
continuers/fillers/unknown charge nothing, and a
genuine turn after a correction still earns credit.
Default off is the gate exactly. Zero deps:
  python3 examples/94_correction_charge.py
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
    ("correction, charge on",
     [(0.15, "A returns"), (0.0, "uh-uh"),
      (0.15, "A returns"), (0.15, "A returns")], True),
    ("correction, charge off",
     [(0.15, "A returns"), (0.0, "uh-uh"),
      (0.15, "A returns"), (0.15, "A returns")], False),
    ("continuer, charge on",
     [(0.15, "A returns"), (0.0, "mm-hmm"),
      (0.15, "A returns"), (0.15, "A returns")], True),
    ("repeated corrections stack to cap",
     [(0.15, "A returns")] + [(0.0, "uh-uh")] * 6, True),
    ("genuine turns after correction still earn",
     [(0.15, "A returns"), (0.0, "uh-uh"),
      (0.15, "A returns"), (0.15, "A returns"),
      (0.15, "A returns")], True)]

for label, texts, charge in CASES:
    plan = context_carry_plan(
        hist(texts),
        soft_probe_correction_charge=charge, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipts"],
               e["bank_probe_escrow_gate"],
               e["bank_probe_correction_charge"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, receipts, gate, "
          f"charge) {judged}")
