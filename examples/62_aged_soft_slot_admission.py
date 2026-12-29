"""Aged soft-slot admission: fresher can beat stronger.

A soft tail banks with its fragility ratio (example 60) and
that ratio ages toward the floor (example 61). Admission to
the slot used to compare stored ratios, so an old strong
tail blocked every fresher softer one forever -- the cache
pathology TinyLFU admission + aging exists to fix. Now the
newcomer must beat the incumbent's AGED ratio: fresh, the
stronger tail holds; aged past the crossover, the fresher
softer tail takes the slot and restores at its own ratio,
never laundered. Zero deps:
  python3 examples/62_aged_soft_slot_admission.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

for new_start in (6.0, 19.0, 22.0, 24.0):
    history = [
        {"start": 0, "end": 2, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.4,
         "text": "old stronger tail"},
        {"start": 2.3, "end": 4, "speaker": "B",
         "decision": "accept", "text": "ship Friday?"},
        {"start": new_start, "end": new_start + 2,
         "speaker": "A", "decision": "accept",
         "boundary_flip_s": 0.2, "text": "fresher softer tail"},
        {"start": new_start + 2.3, "end": new_start + 4,
         "speaker": "B", "decision": "accept",
         "text": "B again"},
        {"start": new_start + 4.3, "end": new_start + 6,
         "speaker": "A", "decision": "accept",
         "boundary_flip_s": 0.61, "text": "A returns"},
    ]
    e = context_carry_plan(history)[4]
    print(f"newcomer at {new_start:>4}s -> slot holds "
          f"{e['prompt']!r} stored={e['bank_stored_ratio']} "
          f"effective={e['bank_ratio']} cap={e['prompt_cap_chars']}")
