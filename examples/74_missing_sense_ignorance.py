"""Missing-sense ignorance mass: what it did not see, priced.

Renormalising surviving fusion weights when an expected sense
is absent sharpens the posterior precisely because the
contradicting evidence was removed. Dempster-Shafer keeps
ignorance as explicit mass instead of redistributing it.
Declare expected_modalities with weights; an absent sense's
share caps corroboration at 1 - ignorance_mass and the output
names the missing sense. Nothing declared = no cap, as before.
Zero deps:
  python3 examples/74_missing_sense_ignorance.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

EVENTS = [
    SenseEvent(Modality.VISION, "invoice", 0.9, bbox=(0, 0, 1, 1)),
    SenseEvent(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8))]

for label, expected in (
        ("nothing declared", None),
        ("speech expected, absent",
         {"vision": 0.4, "ocr": 0.4, "speech": 0.2}),
        ("only seen senses expected", ["vision", "ocr"])):
    out = fuse(EVENTS, expected_modalities=expected)
    claim = out["corroboration"][0]
    print(f"{label}: score={claim['score']} "
          f"ignorance={out['missing_senses']['ignorance_mass']} "
          f"missing={out['missing_senses']['missing']}")
