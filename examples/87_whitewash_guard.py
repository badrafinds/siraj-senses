"""Whitewashing fingerprint: a new label cannot launder a record.

Credibility is keyed by source label, and cold start is a neutral
1.0 -- so a discounted OCR engine renamed overnight starts clean.
whitewash_guard=True fingerprints each source from the journal
(modalities, mean confidence, claim labels, conflict partners); a
label that appears right after a discounted predecessor vanished,
matching on modality plus another axis, inherits half the penalty
and says so (inherited_discount_from). A genuinely different
model, a concurrent label, or verified ground truth starts clean.
Zero deps:
  python3 examples/87_whitewash_guard.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

DAY, NOW = 86400.0, 1_800_000_000.0


def ocr(source, day, conf):
    return [SenseEvent(Modality.OCR, "text", conf,
                       text="Total 4900", source=source,
                       ts=NOW + day * DAY)]


sessions = [ocr("old-ocr", d, 0.82) for d in range(3)]
sessions += [ocr("new-ocr", d, 0.84) for d in (5, 6)]
outcomes = [{"source": "old-ocr", "verified": False,
             "weight": 2.0, "ts": NOW + 2 * DAY}]
for label, dial in (("default  ", False), ("guard on ", True)):
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 6 * DAY,
        whitewash_guard=dial)
    print(label, report["discounts"])
    for s in report["sources"]:
        if "inherited_discount_from" in s:
            print("  inherited from", s["inherited_discount_from"],
                  "axes", s["fingerprint_axes"])
