"""Keep-priced-for: brief quiet cannot launder churn.

Flap-penalty decay started the instant a penalty charged,
so half the price was gone after one half-life whether or
not stability was ever proved. Prometheus keep_firing_for
and the BGP hold-down timer say otherwise: hold the price
for a dwell, then decay. With soft_flap_keep_priced=True a
charged score stays at full price for a quarter of the
return window before the half-life clock starts; after the
dwell decay proceeds exactly as before, never a permanent
floor. It prices the flap penalty, so it needs
soft_flap_penalty above 0; alone it raises. Default off
decays from the charge moment exactly. Zero deps:
  python3 examples/75_keep_priced_for.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = []
for start, flip, word in ((0, 0.12, "one"), (2.3, 0.20, "two"),
                          (9.8, 0.235, "three")):
    HISTORY.append({"start": start, "end": start + 2,
                    "speaker": "A", "decision": "accept",
                    "boundary_flip_s": flip,
                    "text": f"A soft {word}"})
HISTORY.append({"start": 12.1, "end": 13.6, "speaker": "B",
                "decision": "accept", "text": "B"})
HISTORY.append({"start": 13.9, "end": 15.6, "speaker": "A",
                "decision": "accept",
                "boundary_flip_s": 0.61,
                "text": "A returns"})

for keep in (False, True):
    e = context_carry_plan(
        HISTORY, soft_flap_penalty=0.05,
        soft_bank_decay=False,
        soft_flap_keep_priced=keep)[-1]
    print(f"keep_priced={keep} -> "
          f"source_index={e['source_index']} "
          f"prompt={e['prompt']!r}")
