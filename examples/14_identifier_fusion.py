"""Identifier slots in fusion: the checksum is a third sense.

Identifiers used to be skipped as arithmetic, so a misread ISBN
flowed through unchecked. Now label-anchored readings (written or
spoken digit-by-digit) are checksum-checked inside fuse():
agreement on a well-formed identifier accepts, agreement on an
impossible one conflicts, disagreement eliminates the failing
reading but never confirms the survivor, and two well-formed
rivals conflict because the checksum cannot decide.
Zero dependencies:  python3 examples/14_identifier_fusion.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

CASES = [
    ("seen + heard agree", [
        ("ocr", Modality.OCR, "ISBN 978-0-306-40615-7"),
        ("asr", Modality.SPEECH,
         "isbn nine seven eight zero three zero six four zero "
         "six one five seven")]),
    ("agree on impossible", [
        ("ocr", Modality.OCR, "ISBN 9780306406158"),
        ("doc", Modality.TEXT, "ISBN 9780306406158")]),
    ("checksum tie-break", [
        ("ocr", Modality.OCR, "ISBN 9780306406157"),
        ("doc", Modality.TEXT, "ISBN 9780306406158")]),
    ("well-formed rivals", [
        ("ocr", Modality.OCR, "ISBN 9780306406157"),
        ("doc", Modality.TEXT, "ISBN 9791090636071")]),
    ("single bad IBAN", [
        ("ocr", Modality.OCR, "IBAN DE88 3704 0044 0532 0130 00")]),
]

for name, rows in CASES:
    out = fuse([SenseEvent(mod, "x", 0.95, text=text, source=src)
                for src, mod, text in rows])
    claims = [c for c in out["corroboration"]
              if c["kind"].startswith("identifier")]
    conflicts = [c for c in out["conflicts"]
                 if c["kind"].startswith("identifier")]
    for claim in claims:
        route = next(r for r in out["routing"]
                     if r["kind"] == claim["kind"])
        print(f"{name:22} {route['decision'].upper():7} "
              f"{claim['claim']}")
    for conflict in conflicts:
        print(f"{name:22} {'VERIFY':7} {conflict['claim']}")
    if not claims and not conflicts:
        print(f"{name:22} no identifier claim or conflict")
