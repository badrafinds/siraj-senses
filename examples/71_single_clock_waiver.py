"""Single-clock waiver budget: one age, one charge.

Ticket decay priced the same elapsed second twice: while
a challenger waited, the tenure extra faded with incumbent
age AND its probation ticket strength decayed, so combined
relief exceeded what either clock alone would grant --
correlated evidence counted as two confirmations, the flaw
Dempster-Shafer discounting exists to stop. With
soft_single_clock_waiver=True total relief from the extra
at issue is capped at the larger single-clock relief: the
promotion bar is plain + min(extra_now,
extra_at_issue*(1-strength)). A prompt second turn still
waives nearly all (ticket clock); a late one gets only the
fade it waited for (tenure clock). It prices the decaying
ticket, so it needs soft_ticket_decay; alone it raises.
Default off is ticket decay exactly. Zero deps:
  python3 examples/71_single_clock_waiver.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.2,
     "text": "newborn tail"},
    {"start": 2.3, "end": 4.3, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.29,
     "text": "first challenger"},
    {"start": 3.6, "end": 5.6, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.29,
     "text": "second challenger"},
    {"start": 5.9, "end": 7.9, "speaker": "B",
     "decision": "accept", "text": "B"},
    {"start": 8.2, "end": 10.0, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]

for single in (False, True):
    e = context_carry_plan(
        HISTORY, soft_admission_margin=0.1,
        soft_tenure_hangover_s=5,
        soft_challenger_probation=True,
        soft_ticket_decay=True,
        soft_single_clock_waiver=single)[-1]
    print(f"single_clock={single} -> "
          f"source_index={e['source_index']} "
          f"prompt={e['prompt']!r}")
