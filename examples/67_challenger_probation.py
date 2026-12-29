"""Challenger probation: cache-on-second-hit for tenure.

Tenure hangover (example 65) holds a newborn soft incumbent
against any challenger short of a clear win -- right for one
noisy turn, wrong for a speaker who keeps talking soft: the
incumbent is stale news and every later turn is fresh proof.
Cache admission solved this decades ago: admit on the second
request (Maggs & Sitaraman's doorkeeper; SLRU probation), so
one-hit wonders stay out and repeat customers get in.

With soft_challenger_probation=True, a challenger turned
away ONLY by the tenure extra (it cleared the plain
margin/flap bar) earns a ticket; the same speaker's next
soft turn clearing the plain bar promotes past the hangover.
A turn failing the plain bar clears the ticket. It prices
the tenure extra, so it needs soft_tenure_hangover_s > 0;
alone it raises. Default off is reuse split exactly.
Zero deps:
  python3 examples/67_challenger_probation.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan

HISTORY = [
    {"start": 0, "end": 2, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.2,
     "text": "newborn tail"},
    {"start": 2.3, "end": 4.3, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.28,
     "text": "first challenger"},
    {"start": 4.6, "end": 6.6, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.28,
     "text": "second challenger"},
    {"start": 6.9, "end": 8.9, "speaker": "B",
     "decision": "accept", "text": "B"},
    {"start": 9.2, "end": 11, "speaker": "A",
     "decision": "accept", "boundary_flip_s": 0.61,
     "text": "A returns"},
]

for probation in (False, True):
    e = context_carry_plan(
        HISTORY, soft_admission_margin=0.1,
        soft_tenure_hangover_s=5,
        soft_challenger_probation=probation)[4]
    print(f"probation={probation} -> "
          f"source={e['source_index']} "
          f"prompt={e['prompt']!r}")
