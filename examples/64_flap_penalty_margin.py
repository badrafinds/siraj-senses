"""Flap-penalty margin: route-flap damping for the soft slot.

Fading Schmitt admission (example 63) gives the soft slot a
fixed hysteresis margin. But a slot that keeps flipping is
telling you something a quiet slot is not: the boundary
evidence is churning. BGP route-flap damping (RFC 2439)
prices exactly that -- each flap adds a penalty, the penalty
decays exponentially, and reuse demands a clearer win while
the penalty is high, with a ceiling so suppression can never
be permanent.

Here each displacement of a soft incumbent adds
soft_flap_penalty to that speaker's flap score; the score
decays with a half-life of half the return window, is capped
at 0.25, and is added to the admission margin. A solid turn
clears it with the slot. soft_flap_penalty=0 (default) is
example 63 exactly. Zero deps:
  python3 examples/64_flap_penalty_margin.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.4,
     "text": "old stronger tail"},
    {"start": 2.3, "end": 4, "speaker": "B",
     "decision": "accept", "text": "ship Friday?"},
    {"start": 24.0, "end": 26.0, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.2,
     "text": "fresher softer tail"},
    {"start": 26.0, "end": 28.0, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.24,
     "text": "challenger tail"},
    {"start": 28.3, "end": 30.3, "speaker": "B",
     "decision": "accept", "text": "B again"},
    {"start": 30.6, "end": 32.6, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]
for penalty in (0.0, 0.1):
    e = context_carry_plan(
        history, soft_flap_penalty=penalty)[5]
    print(f"penalty={penalty} -> slot holds {e['prompt']!r} "
          f"stored={e['bank_stored_ratio']} "
          f"effective={e['bank_ratio']} "
          f"cap={e['prompt_cap_chars']}")
