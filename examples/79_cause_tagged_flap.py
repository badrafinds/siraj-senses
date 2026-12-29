"""Cause-tagged flap components: rehabilitation, no amnesia.

One flap score decaying at one rate forgets a verified
offence as fast as diarization noise. A probe re-open is
proof the slot flipped under a half-open probe; an
ordinary flip may be label noise. With
soft_flap_cause_tagged=True the ordinary component
decays at half-life window/2 and the probe-reopen
component at half-life window; probe-success halving
cuts ordinary first. Default off is the old score
exactly. Zero deps:
  python3 examples/79_cause_tagged_flap.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HIST = [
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
    # Demoted restore starts a probe; A flips the slot
    # during it, re-opening to the cap.
    {"start": 32.3, "end": 34, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.32,
     "text": "A returns"},
    {"start": 47.3, "end": 49.3, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.3248,
     "text": "challenger"},
    {"start": 49.6, "end": 51.1, "speaker": "B",
     "decision": "accept", "text": "B"},
    {"start": 51.4, "end": 53.4, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "return"},
]
for dial in (False, True):
    e = context_carry_plan(
        HIST, soft_flap_penalty=0.12,
        soft_reuse_split=True, soft_probe_credit=True,
        soft_flap_cause_tagged=dial)[-1]
    print(f"cause_tagged={dial} -> "
          f"source_index={e['source_index']}")
