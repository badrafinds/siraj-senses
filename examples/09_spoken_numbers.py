"""Spoken numbers: ears write words, eyes write digits.

Inverse text normalisation is where ASR numbers break even when
recognition is perfect: "one fifty" is 150, 1.50 or 1:50, and
"fifteen" vs "fifty" differ by a fragile final syllable. Spoken
phrases join the numeric-slot machinery with candidate readings,
so agreement corroborates and disagreement is flagged with its
likely cause -- never silently converted.
Zero dependencies:  python3 examples/09_spoken_numbers.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

CASES = [
    ("teen/tens confusion", "Total 15", "the total is fifty dollars"),
    ("spoken agrees", "Total 50", "the total is fifty dollars"),
    ("one fifty = 150", "Total 150", "total one fifty"),
    ("one fifty = 1.50", "Total 1.50", "total one fifty"),
    ("money tail", "Total 47.50",
     "total forty seven dollars fifty"),
]

for name, seen, heard in CASES:
    out = fuse([
        SenseEvent(Modality.OCR, "text", 0.95, text=seen,
                   source="ocr"),
        SenseEvent(Modality.SPEECH, "speech", 0.9, text=heard,
                   source="asr"),
    ])
    if out["conflicts"]:
        c = out["conflicts"][0]
        print(f"{name:24} CONFLICT severity={c['severity']} "
              f"{c['claim']}")
    else:
        print(f"{name:24} agree -- no conflict")
