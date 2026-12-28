"""Speaker-scoped carry bank: A-B-A restores A's own tail only.

Diarization labels each turn. Another person's words must not
prime this speaker's decode -- but a plain reset on every
speaker change throws away A's names/spelling when A returns
after B's interjection. context_carry_plan banks each speaker's
last trusted turn: B starts clean, A returning within 30 s is
restored from A's own banked tail (never seeded with B's
words), a stale return resets, and a looped/untrusted turn
evicts that speaker's bank entry so poison cannot be restored.
Zero dependencies:  python3 examples/54_speaker_carry.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

history = [
    {"start": 0, "end": 2, "speaker": "A", "decision": "accept",
     "text": "Zephyrine owns the Q3 report"},
    {"start": 2.3, "end": 4, "speaker": "B", "decision": "accept",
     "text": "thanks, I will review it tonight"},
    {"start": 4.3, "end": 6, "speaker": "A", "decision": "accept",
     "text": "as I was saying about Zephyrine"},
    {"start": 100, "end": 102, "speaker": "B", "decision": "accept",
     "text": "much later, a new topic"},
]
for entry in context_carry_plan(history):
    print(f"segment {entry['index']}: carry={entry['carry']} "
          f"reason={entry['reason']} prompt={entry['prompt']!r}")
