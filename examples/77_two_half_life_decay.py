"""Two-half-life decay: forgiveness earned by use, not absence.

BGP damping uses different half-lives for reachable vs
unreachable routes, and reputation decay exists to force
continuous good behaviour -- idle time is not observed
stability. With soft_flap_two_half_life=True the quarter
window after a soft restore that actually seeds a return
decays at the usual half-life (window/2), while idle
stretches decay at half-life window, twice as slow.
Overlapping active stretches merge, never double-count.
It prices the flap penalty, so it needs soft_flap_penalty
above 0; alone it raises. Default off decays uniformly
exactly as before. Zero deps:
  python3 examples/77_two_half_life_decay.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import context_carry_plan


def a(start, flip):
    return {"start": start, "end": start + 2, "speaker": "A",
            "decision": "accept", "boundary_flip_s": flip,
            "text": f"A soft {start}"}


def b(start):
    return {"start": start, "end": start + 1.5, "speaker": "B",
            "decision": "accept", "text": "B"}


def finish(hist):
    hist = hist + [b(hist[-1]["end"] + 0.3)]
    hist.append({"start": hist[-1]["end"] + 0.3,
                 "end": hist[-1]["end"] + 2, "speaker": "A",
                 "decision": "accept", "boundary_flip_s": 0.61,
                 "text": "A returns"})
    return hist


# Charge 0.05 at 2.3 (incumbent ratio 0.625); challenger
# ratio 0.656 at 17.3. Idle: two-half-life leaves the bar
# at 0.660 and holds it. Used: the slot seeded a return
# at 6.4, active decay earns admission.
CASES = {
    "idle": finish([a(0, 0.12), a(2.3, 0.20), a(17.3, 0.225)]),
    "used": finish([a(0, 0.12), a(2.3, 0.20), b(4.6),
                    a(6.4, 0.12), b(8.7), a(17.3, 0.225)]),
}
for name, hist in CASES.items():
    for dial in (False, True):
        e = context_carry_plan(
            hist, soft_flap_penalty=0.05, soft_bank_decay=False,
            soft_flap_two_half_life=dial)[-1]
        print(f"{name} two_half_life={dial} -> "
              f"source_index={e['source_index']}")
