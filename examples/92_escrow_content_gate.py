"""Escrow content gate: a correction is not a backchannel.

Escrowed drain (example 90) forgives any trivial turn
the next genuine turn redeems -- including "uh-uh", a
correction. Negative backchannel forms are evidence
about the probe, not reception feedback, so
soft_probe_escrow_content_gate=True prices the escrow
by the trivial turn's own text (lookup only): pure
continuers (mm-hmm, uh-huh) escrow in full, corrections
(uh-uh, nuh-uh, mm-mm, no) drain permanently, hesitation
fillers (uh, um) escrow at half, and ambiguous yeah /
anything unrecognised escrows in full as unknown --
never punish what we cannot classify. Default off is
escrow exactly. Zero deps:
  python3 examples/92_escrow_content_gate.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(trivial):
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
    for dur, text in [(0.15, "A returns"), (0.0, trivial),
                      (0.15, "A returns"),
                      (0.15, "A returns")]:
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
      "soft_probe_escrow": True}

for label, trivial, gate in [
        ("continuer mm-hmm, gated", "mm-hmm", True),
        ("correction uh-uh, gated", "uh-uh", True),
        ("filler um, gated", "um", True),
        ("ambiguous yeah, gated", "yeah", True),
        ("correction uh-uh, gate off", "uh-uh", False)]:
    plan = context_carry_plan(
        hist(trivial),
        soft_probe_escrow_content_gate=gate, **KW)
    judged = [(e["bank_probe_credit"],
               e["bank_probe_receipts"],
               e["bank_probe_escrow"],
               e["bank_probe_escrow_returned"],
               e["bank_probe_escrow_gate"])
              for e in plan
              if e["bank_probe_workload"] is not None]
    print(f"{label} -> (credit, receipts, escrow, "
          f"returned, gate) {judged}")
