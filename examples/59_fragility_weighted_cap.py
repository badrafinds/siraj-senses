"""Fragility-weighted cap: prime in proportion to label proof.

Flip distance |boundary - midpoint| is a distance, not a
switch: 0.03 s is fragile (no restore, example 58) and
0.61 s is solid (full restore), but 0.3 s is neither -- the
label is probably right, not proof. Between the fragile
edge (0.1 s) and the solid edge (0.5 s) the prompt cap now
scales linearly with flip distance, and a soft turn never
banks, so its maybe-other-speaker tail cannot be restored
later at full cap. Zero dependencies:
  python3 examples/59_fragility_weighted_cap.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

for flip in (0.03, 0.2, 0.3, 0.61):
    history = [
        {"start": 0, "end": 2, "speaker": "A",
         "decision": "accept",
         "text": "Zephyrine owns the roadmap"},
        {"start": 2.3, "end": 4, "speaker": "B",
         "decision": "accept", "text": "shall we ship it Friday"},
        {"start": 4.3, "end": 6, "speaker": "A",
         "decision": "accept", "text": "yes, Zephyrine leads",
         "boundary_flip_s": flip},
    ]
    entry = context_carry_plan(history)[2]
    print(f"flip={flip:.2f}s carry={entry['carry']} "
          f"reason={entry['reason']} "
          f"soft={entry['boundary_soft']} "
          f"ratio={entry['fragility_ratio']} "
          f"cap={entry['prompt_cap_chars']}")
