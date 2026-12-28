"""Soft-bank ratio memory: uncertainty survives the bank.

A soft turn (flip distance 0.1-0.5 s, example 59) used to
never bank, so a speaker whose only tail was soft lost all
context on return. Now it banks in a separate soft slot
WITH its fragility ratio: a later return with no fresh
solid tail restores it at a cap scaled by that ratio --
never laundered to full, never totally reset. A solid bank
still outranks the soft slot. Zero dependencies:
  python3 examples/60_soft_bank_ratio_memory.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.3,
     "text": "Zephyrine owns the roadmap"},
    {"start": 2.3, "end": 4, "speaker": "B",
     "decision": "accept", "text": "shall we ship it Friday"},
    {"start": 4.3, "end": 6, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "yes, Zephyrine leads"},
]
entry = context_carry_plan(history)[2]
print(f"carry={entry['carry']} reason={entry['reason']} "
      f"soft_restore={entry['bank_soft_restore']} "
      f"bank_ratio={entry['bank_ratio']} "
      f"cap={entry['prompt_cap_chars']} "
      f"prompt={entry['prompt']!r}")
