"""Ticket decay: probation remembers, but it also forgets.

Challenger probation (example 67) gave a turned-away
challenger a binary ticket: the next soft turn clearing
the plain bar promoted past the tenure hangover, however
late it came. A doorkeeper that never clears admits
everything; forgetting-factor estimators weight old
evidence by 0.5**(age/half-life). With
soft_ticket_decay=True the waiver strength decays with
half-life hangover/2 from the earning turn, and the
promotion bar is plain + tenure_extra*(1-strength): a
prompt second turn waives nearly all the extra, a late
one waives little and must win almost outright. The
ticket timestamp never refreshes. It prices the ticket,
so it needs soft_challenger_probation; alone it raises.
Default off is probation exactly. Zero deps:
  python3 examples/69_ticket_decay.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.2,
     "text": "newborn tail"},
    {"start": 2.3, "end": 4.3, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.28,
     "text": "first challenger"},
    {"start": 4.6, "end": 6.6, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.28,
     "text": "late second challenger"},
    {"start": 6.9, "end": 8.9, "speaker": "B",
     "decision": "accept", "text": "B"},
    {"start": 9.2, "end": 11, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]

for decay in (False, True):
    e = context_carry_plan(
        HISTORY, soft_admission_margin=0.1,
        soft_tenure_hangover_s=5,
        soft_challenger_probation=True,
        soft_ticket_decay=decay)[4]
    print(f"ticket_decay={decay} -> "
          f"source_index={e['source_index']} "
          f"prompt={e['prompt']!r}")
