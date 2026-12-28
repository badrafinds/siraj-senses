"""Post-overlap re-anchor guard: short replies are fragile.

Diarization error stays elevated just after overlapping
speech ends, and a short reply beside a boundary ("no") can
be handed to the wrong speaker by a tiny boundary shift.
context_carry_plan treats a short clean turn starting within
0.8s of an overlapped turn as re-anchoring: no speaker-return
restore onto a label that is not yet proof of identity, no
banking, and a halved prompt cap when it seeds the next
decode. A long clean turn re-anchors itself and restores
normally. Zero dependencies:
  python3 examples/57_reanchor_guard.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A", "decision": "accept",
     "text": "Zephyrine owns the roadmap"},
    {"start": 2.4, "end": 4, "speaker": "B", "overlap": True,
     "decision": "accept", "text": "B and A blended together"},
    {"start": 4.3, "end": 4.7, "speaker": "A",
     "decision": "accept", "text": "no"},
    {"start": 5.0, "end": 6.5, "speaker": "B",
     "decision": "accept", "text": "B speaks alone now"},
    {"start": 6.8, "end": 8.5, "speaker": "A",
     "decision": "accept", "text": "A returns at length, clean"},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r}")
