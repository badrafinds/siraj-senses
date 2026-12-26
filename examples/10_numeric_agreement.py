"""Numeric agreement: agreement routing can act on.

Senses agreeing on a labelled number used to mean only "no
conflict". Now it emits a corroboration claim trust routing can
accept -- with invented guards: shared ambiguity ("1,234" seen
and read, both unsure) is not agreement and claims no value,
correlated witnesses (same source) earn nothing, and near
agreement (1000 vs 1001) claims a range, never a picked value.
Zero dependencies:  python3 examples/10_numeric_agreement.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

CASES = [
    ("exact agree", [("ocr", Modality.OCR, "Total 50"),
                     ("asr", Modality.SPEECH,
                      "the total is fifty dollars")]),
    ("shared ambiguity", [("ocr", Modality.OCR, "Total 1,234"),
                          ("doc", Modality.TEXT, "Total 1,234")]),
    ("one-sided ambiguity", [("ocr", Modality.OCR, "Total 150"),
                             ("asr", Modality.SPEECH,
                              "total one fifty")]),
    ("near agreement", [("ocr", Modality.OCR, "Total 1000"),
                        ("doc", Modality.TEXT, "Total 1001")]),
    ("same witness twice", [("vlm", Modality.OCR, "Total 50"),
                            ("vlm", Modality.SPEECH,
                             "total fifty")]),
    ("third sense objects", [("ocr", Modality.OCR, "Total 50"),
                             ("asr", Modality.SPEECH,
                              "total fifty"),
                             ("doc", Modality.TEXT, "Total 15")]),
]

for name, rows in CASES:
    out = fuse([SenseEvent(mod, "x", 0.95, text=text, source=src)
                for src, mod, text in rows])
    claims = [c for c in out["corroboration"]
              if c["kind"] == "numeric_slot_agreement"]
    if not claims:
        print(f"{name:22} no claim -- not independent agreement")
        continue
    route = next(r for r in out["routing"]
                 if r["kind"] == "numeric_slot_agreement")
    print(f"{name:22} {route['decision'].upper():7} "
          f"score={claims[0]['score']}  {claims[0]['claim']}")
