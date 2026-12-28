"""Overlap guard: two voices in one turn never prime a decode.

Overlapped speech is where ASR blends two voices into one
plausible wrong sentence. context_carry_plan now refuses to
seed from an overlapped turn, refuses to prime an overlapped
incoming turn (not even from the speaker's own banked tail),
and never banks a blended turn -- while a small overlap_ratio
(a backchannel "mm-hm") is tolerated, and a speaker-return
restore from the clean bank is not blocked by someone else's
overlap. Zero dependencies:
  python3 examples/56_overlap_guard.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A", "decision": "accept",
     "text": "Zephyrine owns the roadmap"},
    {"start": 2.4, "end": 4, "speaker": "B", "overlap": True,
     "decision": "accept", "text": "B and A blended together"},
    {"start": 4.4, "end": 6, "speaker": "A",
     "decision": "accept", "text": "A returns, clean"},
    {"start": 6.4, "end": 8, "speaker": "A", "overlap": True,
     "decision": "accept", "text": "both again at once"},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r}")
