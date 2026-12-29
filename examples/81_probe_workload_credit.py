"""Workload-validated probe credit: trivial turns earn nothing.

A half-open probe that exercised nothing proves nothing:
any solid probe turn used to halve the flap score, even a
0.1 s "ok". With soft_probe_workload=True the halving
credit scales with probe-turn duration over
reanchor_max_duration_s; below quarter workload it earns
no credit and stays on probe. Default off is the old
halving exactly. Zero deps:
  python3 examples/81_probe_workload_credit.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

def hist(dur):
    return [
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
        # Demoted restore starts a probe; this solid
        # return is the probe turn being judged.
        {"start": 32.3, "end": 32.3 + dur, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.61,
         "text": "A returns"},
        {"start": 34.3, "end": 36, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.3,
         "text": "soft incumbent"},
        {"start": 36.3, "end": 38, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.38,
         "text": "challenger"},
        {"start": 62.3, "end": 64, "speaker": "B",
         "decision": "accept", "text": "B third"},
        {"start": 64.3, "end": 66, "speaker": "A",
         "decision": "accept", "boundary_flip_s": 0.61,
         "text": "A returns"}]

for dur in (1.7, 0.5, 0.1):
    for dial in (False, True):
        plan = context_carry_plan(
            hist(dur), soft_flap_penalty=0.25,
            soft_reuse_split=True, soft_probe_credit=True,
            soft_probe_workload=dial)
        print(f"probe_dur={dur} workload={dial} -> "
              f"credit={plan[4]['bank_probe_credit']} "
              f"source_index={plan[-1]['source_index']}")
