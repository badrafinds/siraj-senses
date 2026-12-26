"""Semantic turn-taking: commit fast when finished, wait when not.

A fixed 800 ms silence threshold either cuts off thinking pauses
or makes every turn sluggish. assess_turn() reads the partial
transcript instead: finished -> commit at 250 ms of silence,
dangling -> wait 1600 ms, unsure -> the classic 800 ms.
Zero dependencies:  python3 examples/05_turn_taking.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import assess_turn

CASES = [
    ("Read the total please.", 300),        # finished: commit fast
    ("I understand your point, but", 900),  # thinking: keep waiting
    ("my number is um", 900),               # filler: keep waiting
    ("uh-huh", 900),                        # backchannel: not a turn
    ("send the invoice today", 500),        # no cue: classic middle
]

for text, silence in CASES:
    v = assess_turn(text, silence_ms=silence)
    print(f"{v['decision']:6} after {silence:4} ms silence "
          f"(needs {v['required_silence_ms']:4})  {text!r}  "
          f"[{v['state']}: {', '.join(v['reasons'])}]")
