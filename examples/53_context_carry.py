"""Context-reset guard: a loop must never seed the next decode.

Whisper-style ASR conditions each window on the previous text.
That keeps a split sentence consistent -- and lets one looped
hallucination ("thanks for watching" x8 over noise) prime every
later window. context_carry_plan gates carry on trust as well
as time: long pause, looped or untrusted previous, and empty
previous reset hard; a continued (max-length-cut) utterance
always carries; otherwise a tail-capped prompt carries.
listen_stream honours the plan live, passing initial_prompt
(or None on a reset) to transcribers that accept it.
Zero dependencies:  python3 examples/53_context_carry.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "text": "the meeting is on Tuesday",
     "decision": "accept"},
    {"start": 2.4, "end": 4, "text": "bring the quarterly report",
     "decision": "accept"},
    {"start": 9, "end": 14, "text": "thanks for watching " * 8,
     "decision": "verify"},
    {"start": 14.2, "end": 16, "text": "a new speaker starts here",
     "decision": "accept"},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r}")
