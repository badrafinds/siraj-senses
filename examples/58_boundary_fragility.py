"""Boundary-fragility guard: a 30 ms shift flips the speaker.

Word-to-speaker assignment flips when the diarization boundary
crosses the word's midpoint, so |boundary - midpoint| is how
far the boundary must move to hand the turn to the other
speaker. A short "no" beside a boundary can flip on 0.03 s
while solid words sit 0.6 s+ away. Callers who compute that
distance pass it as boundary_flip_s; at or below 0.1 s the
label is fragile -- no bank restore, no banking, halved seed
cap. No preceding overlap needed. Zero dependencies:
  python3 examples/58_boundary_fragility.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A", "decision": "accept",
     "text": "Zephyrine owns the roadmap"},
    {"start": 2.3, "end": 4, "speaker": "B", "decision": "accept",
     "text": "shall we ship it Friday"},
    {"start": 4.3, "end": 4.52, "speaker": "A",
     "decision": "accept", "text": "no", "boundary_flip_s": 0.03},
    {"start": 5.0, "end": 6.5, "speaker": "B",
     "decision": "accept", "text": "B speaks alone now"},
    {"start": 6.8, "end": 8.5, "speaker": "A",
     "decision": "accept", "text": "A returns at length, clean",
     "boundary_flip_s": 0.61},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r}")
