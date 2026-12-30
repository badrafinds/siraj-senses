"""Partner-diversity forgiveness: one accomplice cannot farm it.

inheritance_forgiveness lets a relabelled source earn its way out
with banked unique proof -- but one friendly weak partner makes
that proof large every session, so a relabel + sockpuppet pair
manufactures forgiveness. partner_diversity=True weights banked
credit by corroborating-partner history: repeats with the same
partner decay x0.5, a new partner pays full, and no single
partner contributes more than half. Varied genuine probation is
unaffected; single-accomplice farming stalls at half forever.
Zero deps:
  python3 examples/91_partner_diversity.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

DAY, NOW = 86400.0, 1_800_000_000.0


def history(partners):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for i, partner in enumerate(partners):
        d = 5 + i
        sessions.append([
            SenseEvent(Modality.VISION, "invoice", 0.5,
                       bbox=(.1, .1, .9, .9), source=partner,
                       ts=NOW + d * DAY),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="new-ocr", ts=NOW + d * DAY)])
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


for label, partners, diverse in (
        ("accomplice x3 raw ", ["yolo"] * 3, False),
        ("accomplice x3 div ", ["yolo"] * 3, True),
        ("accomplice x6 div ", ["yolo"] * 6, True),
        ("varied x3 div     ", ["yolo", "detr", "owl"], True),
        ("mixed div         ", ["yolo", "yolo", "detr"], True)):
    sessions, outcomes = history(partners)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + (4 + len(partners)) * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=diverse)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "new-ocr discount", new["discount"],
          "raw banked", new["unique_proof_banked"],
          "diverse", new.get("partner_diversity_banked", "-"),
          "partners", new.get("forgiveness_partners", "-"),
          "forgiven", new["inheritance_forgiven"],
          new["standing"])
