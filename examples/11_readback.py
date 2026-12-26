"""Read-back confirmation: verify in a different encoding.

Fusion says verify; this says how. The agent speaks candidate
readings digit-by-digit ("five zero", never "fifty" -- fifteen/
fifty differ by one fragile syllable) and the human must produce
the digits. "yes"/"roger"/a bare cardinal confirm nothing; a
correction is the full digit sequence and refutes the replaced
reading for credibility learning.
Zero dependencies:  python3 examples/11_readback.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import (Modality, SenseEvent, fuse,
                          parse_readback_reply, plan_readback)

out = fuse([SenseEvent(Modality.OCR, "x", 0.95, text="Total 15",
                       source="ocr"),
            SenseEvent(Modality.SPEECH, "x", 0.95,
                       text="total fifty", source="asr")],
           stakes="high")
conflict = next(c for c in out["conflicts"]
                if c.get("likely_cause") ==
                "teen_tens_confusion_suspect")
print("conflict:", conflict["claim"])
plan = plan_readback(conflict, stakes="high")
print("agent says:", plan["prompt"])
for reply in ("yes", "fifty", "one five", "five zero"):
    verdict = parse_readback_reply(plan, reply)
    print(f"human: {reply!r:12} -> {verdict['verdict']}"
          f"  value={verdict['value']}"
          f"  journal={verdict['journal_outcome']}")
