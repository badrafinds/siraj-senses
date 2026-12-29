"""Tenure hangover: min-speech-duration for the soft slot.

Flap damping (example 64) prices a slot that keeps flipping.
Tenure hangover prices the opposite moment: a tail banked a
fraction of a second ago has not yet proved it is the
speaker's real tail, so the very next soft turn should not
evict it on noise -- the same reason VAD min-speech-duration
drops bursts too short to be speech, and SLRU caches make a
new entry serve probation before it can displace protected
data.

With soft_tenure_hangover_s > 0, a challenger facing an
incumbent younger than the hangover must clear the margin
bar by an extra margin_eff * (1 - age/hangover): aged +
2*margin_eff at age 0 (only a clear win displaces a
newborn), fading to the plain margin bar as tenure is
served, so it can never lock the slot. It prices the
margin/flap bar, so it needs soft_admission_margin or
soft_flap_penalty above 0 -- alone it raises instead of
silently doing nothing. Default 0 is example 64 exactly.
Zero deps:
  python3 examples/65_tenure_hangover.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def history(challenger_start):
    return [
        {"start": 0, "end": 2, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.2,
         "text": "newborn tail"},
        {"start": challenger_start, "end": challenger_start + 2,
         "speaker": "A", "decision": "accept",
         "boundary_flip_s": 0.28, "text": "challenger tail"},
        {"start": challenger_start + 2.3,
         "end": challenger_start + 4, "speaker": "B",
         "decision": "accept", "text": "B"},
        {"start": challenger_start + 4.3,
         "end": challenger_start + 6, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.61,
         "text": "A returns"},
    ]

for start in (2.3, 4.5, 7.0):
    for tenure in (0, 5):
        e = context_carry_plan(
            history(start), soft_admission_margin=0.1,
            soft_tenure_hangover_s=tenure)[3]
        print(f"challenger at {start}s tenure={tenure} -> "
              f"slot holds {e['prompt']!r}")
