"""Half-open probe credit: recovery is earned, not timed.

Reuse split (example 66) demotes a churned slot's restore
to the floor cap -- but then what? A circuit breaker does
not resume full traffic after cooldown: it admits a bounded
probe, success closes it, failure re-opens it for a fresh
cooldown. With soft_probe_credit=True the demoted restore
is that probe: if the speaker's turn banks solid, the flap
score is halved and kept (gradual recovery, not amnesty);
if a soft turn flips the slot again, the breaker re-opens
-- score to the cap and the next restore demotes regardless
of aged ratio. It prices the reuse demotion, so it needs
soft_reuse_split; alone it raises. Default off is reuse
split exactly. Zero deps:
  python3 examples/68_half_open_probe_credit.py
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
     "decision": "accept", "boundary_flip_s": 0.32,
     "text": "probe turn flips again"},
    {"start": 34.3, "end": 36, "speaker": "B",
     "decision": "accept", "text": "B third"},
    {"start": 36.3, "end": 38, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]

for probe in (False, True):
    e = context_carry_plan(
        HISTORY, soft_flap_penalty=0.25,
        soft_reuse_split=True,
        soft_probe_credit=probe)[6]
    print(f"probe_credit={probe} -> "
          f"demoted={e['bank_reuse_demoted']} "
          f"bank_ratio={e['bank_ratio']}")
