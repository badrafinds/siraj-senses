"""Inheritance forgiveness: probation paid in unique proof.

whitewash_guard makes a relabelled discounted source inherit half
its penalty -- but static inheritance punishes a genuinely fixed
model until a verified outcome exempts it outright.
inheritance_forgiveness=True lets the candidate earn its way out:
its own leave-one-sense-out unique credit banks per session and
forgives the inherited penalty linearly (1.0 banked clears it).
Echo agreement beside a near-certain partner banks ~0, however
often they agree, so the fee is paid in proof, not volume.
Zero deps:
  python3 examples/89_inheritance_forgiveness.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

DAY, NOW = 86400.0, 1_800_000_000.0


def history(partner, days=(5, 6)):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for d in days:
        sessions.append([
            SenseEvent(Modality.VISION, "invoice", partner,
                       bbox=(.1, .1, .9, .9), source="yolo",
                       ts=NOW + d * DAY),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="new-ocr", ts=NOW + d * DAY)])
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


for label, partner, days, forgive in (
        ("guard only    ", 0.5, (5, 6), False),
        ("unique proof  ", 0.5, (5, 6), True),
        ("echo partner  ", 0.99, (5, 6), True),
        ("proof x3      ", 0.5, (5, 6, 7), True)):
    sessions, outcomes = history(partner, days)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + max(days) * DAY,
        whitewash_guard=True, inheritance_forgiveness=forgive)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "new-ocr discount", new["discount"],
          "banked", new.get("unique_proof_banked", "-"),
          "forgiven", new.get("inheritance_forgiven", "-"),
          new["standing"])
