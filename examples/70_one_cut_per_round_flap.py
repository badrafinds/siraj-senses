"""One-cut-per-round flap: a burst is one churn event.

Flap-penalty margin charged every soft-slot flip, so five
soft turns in one breath stacked the score toward the cap
as if the slot had churned across five separate returns.
TCP/Netflix congestion control cuts at most once per round
trip -- drops from calls admitted before the last cut are
one epoch -- and RFC 2439 stops a suppressed route
accumulating penalty, so continued flapping cannot extend
suppression. With soft_flap_one_cut=True the penalty is
charged at most once per speaker-return round: a round
ends when another speaker banks or the return window
lapses since the charge, and the next flip after that
charges again, so churn across separate returns still
compounds. An uncharged flip does not refresh decay. It
prices the flap penalty, so it needs soft_flap_penalty
above 0; alone it raises. Default off stacks exactly as
before. Zero deps:
  python3 examples/70_one_cut_per_round_flap.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = []
for i, flip in enumerate((0.12, 0.20, 0.28, 0.36, 0.40)):
    HISTORY.append({"start": i * 2.3, "end": i * 2.3 + 2,
                    "speaker": "A", "decision": "accept",
                    "boundary_flip_s": flip,
                    "text": f"tail{i}"})
HISTORY.append({"start": 11.5, "end": 13, "speaker": "B",
                "decision": "accept", "text": "B"})
HISTORY.append({"start": 13.3, "end": 15, "speaker": "A",
                "decision": "accept",
                "boundary_flip_s": 0.61,
                "text": "A returns"})

for one_cut in (False, True):
    e = context_carry_plan(
        HISTORY, soft_flap_penalty=0.05,
        soft_flap_one_cut=one_cut)[-1]
    print(f"one_cut={one_cut} -> "
          f"source_index={e['source_index']} "
          f"prompt={e['prompt']!r}")
