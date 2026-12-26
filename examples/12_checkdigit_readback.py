"""Checksum tie-break + read-back that teaches credibility.

Two senses disagree on an ISBN: OCR reads ...4100, a document
sense reads ...4101. The ISBN-13 checksum eliminates the second
deterministically (it cannot be the issued identifier) -- but a
pass is only well-formed (~1 in 10 false pass), so it confirms
nothing. For a money total with no checksum, the human read-back
decides, and apply_readback journals the verdict per source:
winner verified, loser refuted, so credibility learns.
Zero dependencies:  python3 examples/12_checkdigit_readback.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (EventJournal, apply_readback,
                          checksum_tiebreak, plan_readback)

tie = checksum_tiebreak(["9783161484100", "9783161484101"],
                        "isbn13")
print("isbn survivors:", tie["survivors"],
      "eliminated:", tie["eliminated"],
      "confirmed:", tie["confirmed"])

plan = plan_readback({"slot": "total", "value": None,
                      "readings": ["15", "50"],
                      "likely_cause":
                      "teen_tens_confusion_suspect"},
                     stakes="high")
print("agent says:", plan["prompt"])
with tempfile.TemporaryDirectory() as tmp:
    journal = EventJournal(str(pathlib.Path(tmp) / "j.db"))
    out = apply_readback(journal, plan, "one five",
                         {"15": "ocr", "50": "asr"})
    print("human: 'one five' ->", out["verdict"], out["value"])
    for outcome in journal.outcomes():
        print("journal:", outcome["source"],
              "verified" if outcome["verified"] else "refuted",
              "-", outcome["note"])
    journal.close()
