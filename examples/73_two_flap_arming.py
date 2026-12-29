"""Two-flap arming: one flip is a blip, two are churn.

Flap-penalty margin charged every soft-slot flip, so one
legitimate change priced the slot like repeated churn --
the flaw RFC 7196 fixed by raising the BGP suppress
threshold, and the reason Prometheus alerts sit pending
until the condition holds. With soft_flap_two_arming=True
the first flip in a round is free and only arms a pending
mark; the penalty charges on the second flip inside the
same return window. A lone flip followed by quiet never
prices the slot. Combined with soft_flap_one_cut, the
charged round then caps further stacking. It prices the
flap penalty, so it needs soft_flap_penalty above 0;
alone it raises. Default off charges every flip exactly.
Zero deps:
  python3 examples/73_two_flap_arming.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = []
for i, (flip, word) in enumerate(
        ((0.12, "one"), (0.20, "two"), (0.22, "three"))):
    HISTORY.append({"start": i * 2.3, "end": i * 2.3 + 2,
                    "speaker": "A", "decision": "accept",
                    "boundary_flip_s": flip,
                    "text": f"A soft {word}"})
HISTORY.append({"start": 6.9, "end": 8.4, "speaker": "B",
                "decision": "accept", "text": "B"})
HISTORY.append({"start": 8.7, "end": 10.4, "speaker": "A",
                "decision": "accept",
                "boundary_flip_s": 0.61,
                "text": "A returns"})

for arming in (False, True):
    e = context_carry_plan(
        HISTORY, soft_flap_penalty=0.05,
        soft_flap_two_arming=arming)[-1]
    print(f"two_arming={arming} -> "
          f"source_index={e['source_index']} "
          f"prompt={e['prompt']!r}")
