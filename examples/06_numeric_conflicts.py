"""Numeric slot conflicts: when senses read different numbers.

A misread digit produces fluent, plausible output -- the invoice
total is simply wrong. find_conflicts() compares labelled numbers
across senses, never guessing a separator: "1,234" keeps both
readings {1234, 1.234}, so US/EU formats agree instead of
false-conflicting, while a real 10x disagreement is flagged with
its likely cause for verification (never silently corrected).
Zero dependencies:  python3 examples/06_numeric_conflicts.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

CASES = [
    ("decimal shift (lost zero)",
     "Total 4,900 DZD", "Total 490 DZD"),
    ("US vs EU separators (agree)",
     "Total 1,234.56", "Total 1.234,56"),
    ("ambiguous separator (agree)",
     "Total 1,234", "Total 1234"),
    ("sign flip (dropped parentheses)",
     "balance (450.00)", "balance 450.00"),
    ("digit transposition",
     "total 123", "total 132"),
]

for name, seen, read in CASES:
    out = fuse([
        SenseEvent(Modality.OCR, "text", 0.95, text=seen, source="ocr"),
        SenseEvent(Modality.TEXT, "doc", 0.9, text=read, source="doc"),
    ])
    if out["conflicts"]:
        c = out["conflicts"][0]
        print(f"{name:36} CONFLICT severity={c['severity']} "
              f"{c['claim']}")
    else:
        print(f"{name:36} agree -- no conflict")
