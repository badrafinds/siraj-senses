"""Identifier outcome loop: NATO read-back closes the circuit.

Fusion eliminates an impossible ISBN reading but cannot confirm
the survivor. The plan speaks only the survivor, digit by digit;
the eliminated reading is never offered (offering an impossible
value invites yes-bias). The human produces the identifier --
letters as NATO words, digits as digit words -- and the verdict
journals per source, so credibility learns who misread.
A produced value failing its own checksum journals nothing.
Zero dependencies:  python3 examples/15_identifier_readback.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, Modality, SenseEvent,
                          apply_identifier_readback, fuse,
                          identifier_words,
                          plan_identifier_readback)

out = fuse([
    SenseEvent(Modality.OCR, "x", 0.95, source="ocr",
               text="ISBN 9780306406157"),
    SenseEvent(Modality.TEXT, "x", 0.9, source="doc",
               text="ISBN 9780306406158"),  # checksum fails
])
claim = next(c for c in out["corroboration"]
             if c["kind"] == "identifier_checksum_tiebreak")
plan = plan_identifier_readback(claim)
print("prompt :", plan["prompt"])
print("offered:", [r["value"] for r in plan["readings"]],
      "| eliminated, never spoken:", plan["eliminated"])

with tempfile.TemporaryDirectory() as tmp:
    journal = EventJournal(f"{tmp}/journal.db")
    reply = identifier_words(claim["value"])  # human produces it
    verdict = apply_identifier_readback(
        journal, plan, reply,
        {"9780306406157": "ocr", "9780306406158": "doc"})
    print("reply  :", reply)
    print("verdict:", verdict["verdict"], verdict["value"],
          "| recorded:", [(r["source"], r["verified"])
                          for r in verdict["recorded"]])
    # Producing the impossible reading confirms nothing.
    bad = apply_identifier_readback(
        journal, plan, identifier_words("9780306406158"),
        {"9780306406157": "ocr", "9780306406158": "doc"})
    print("impossible produced:", bad["verdict"],
          "| recorded:", bad["recorded"])
    journal.close()
