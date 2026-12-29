"""Soft-bank ageing: proof and freshness both priced.

A soft tail (example 60) banks with its fragility ratio.
Restoring it 2 seconds later and 28 seconds later are not
the same evidence, so the stored ratio decays linearly
toward the re-anchor floor across the speaker-return
window: fresh restore near the stored ratio, window-edge
restore at the floor, never a cliff to total reset inside
the window. A solid bank does not decay. Zero deps:
  python3 examples/61_soft_bank_ageing.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

for return_start in (4.3, 17.0, 32.0):
    history = [
        {"start": 0, "end": 2, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.3,
         "text": "Zephyrine owns the roadmap"},
        {"start": 2.3, "end": 4, "speaker": "B",
         "decision": "accept", "text": "shall we ship it Friday"},
        {"start": return_start, "end": return_start + 2,
         "speaker": "A", "decision": "accept",
         "boundary_flip_s": 0.61, "text": "yes, Zephyrine leads"},
    ]
    e = context_carry_plan(history)[2]
    print(f"age={e['bank_age_s']}s stored={e['bank_stored_ratio']} "
          f"effective={e['bank_ratio']} cap={e['prompt_cap_chars']}")
