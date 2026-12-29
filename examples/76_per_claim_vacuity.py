"""Per-claim vacuity attribution: price what was not seen,
per claim.

Session-global ignorance caps every claim alike, but a missing
speech sense cannot contradict "text printed on invoice" -- it
never needed ears. With per_claim_vacuity, each claim's
ignorance is the missing share among only the senses that
could support or contradict its kind, its vacuity vector names
the absent shares, and cap_lift_sense says which sense to run
to lift the cap. Zero deps:
  python3 examples/76_per_claim_vacuity.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

EVENTS = [
    SenseEvent(Modality.VISION, "invoice", 0.9, bbox=(0, 0, 1, 1)),
    SenseEvent(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8))]
EXPECTED = {"vision": 0.4, "ocr": 0.4, "speech": 0.2}

for label, kwargs in (
        ("session-global", {}),
        ("per-claim vacuity", {"per_claim_vacuity": True})):
    out = fuse(EVENTS, expected_modalities=EXPECTED, **kwargs)
    claim = out["corroboration"][0]
    print(f"{label}: {claim['kind']} score={claim['score']} "
          f"ignorance={claim['ignorance_mass']} "
          f"vacuity={claim.get('vacuity')} "
          f"cap_lift={claim.get('cap_lift_sense')}")
