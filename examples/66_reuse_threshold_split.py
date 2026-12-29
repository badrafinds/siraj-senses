"""Reuse-threshold split: suppress and reuse differ.

Flap damping (example 64) raises the ADMISSION bar for a
churning soft slot, but a slot that already churned could
still seed a speaker return at its aged ratio. BGP damping
never conflates the two: a route is suppressed above one
threshold and reused only below a lower one.

With soft_reuse_split=True, a soft restore must also clear
a reuse bar -- aged ratio >= floor + flap_score/2, score
decayed to the return moment -- else the tail still
restores but primes at the floor cap only
(bank_reuse_demoted). Admission stops new churn; the reuse
split stops old churn from seeding. It prices the flap
score, so it needs soft_flap_penalty > 0; alone it raises
instead of silently doing nothing. Default off is example
65 exactly. Zero deps:
  python3 examples/66_reuse_threshold_split.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.4,
     "text": "old stronger tail"},
    {"start": 2.3, "end": 4, "speaker": "B",
     "decision": "accept", "text": "B"},
    {"start": 28, "end": 30, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.14,
     "text": "weak challenger tail"},
    {"start": 30.3, "end": 32, "speaker": "B",
     "decision": "accept", "text": "B again"},
    {"start": 32.3, "end": 34, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]

for penalty in (0.1, 0.25):
    for split in (False, True):
        e = context_carry_plan(
            HISTORY, soft_flap_penalty=penalty,
            soft_reuse_split=split)[4]
        print(f"penalty={penalty} split={split} -> "
              f"bank_ratio={e['bank_ratio']} "
              f"demoted={e['bank_reuse_demoted']} "
              f"cap={e['prompt_cap_chars']}")
