"""Fading Schmitt admission: hysteresis that ages away.

Aged admission (example 62) lets a fresher softer tail take
the soft slot once ageing prices the incumbent below it --
but right at the crossover, alternating soft turns could
thrash the slot and churn the seed text on noise. A Schmitt
trigger stops that chatter with two thresholds (Silero VAD:
speech starts at probability 0.5, ends only below 0.35).
Here the margin itself fades with the incumbent's age:
full for a fresh incumbent, zero at the return-window edge,
so a stale tail can never block freshness forever.
soft_admission_margin=0 (default) is example 62 exactly.
Zero deps:
  python3 examples/63_fading_schmitt_admission.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

for new_start in (24.0, 28.0, 40.0):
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
    for margin in (0.0, 0.1):
        e = context_carry_plan(
            history, soft_admission_margin=margin)[4]
        print(f"newcomer at {new_start:>4}s margin={margin} "
              f"-> slot holds {e['prompt']!r} "
              f"stored={e['bank_stored_ratio']} "
              f"effective={e['bank_ratio']} "
              f"cap={e['prompt_cap_chars']}")
