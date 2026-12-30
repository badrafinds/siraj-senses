"""Partner standing: novelty is not independence.

partner_diversity stops one accomplice farming forgiveness, but
rotating fresh sockpuppet partners defeats it: each new label
pays the full first-session rate. partner_standing=True also
prices each partner by its own independent prior journal
history -- sessions before the corroboration that did not
include the candidate -- at (n+1)/(n+3): a fresh label
corroborates at 1/3 (floored, never zero), an established
partner approaches full rate, and history earned beside the
candidate or after the fact launders nothing. Zero deps:
  python3 examples/93_partner_standing.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

DAY, NOW = 86400.0, 1_800_000_000.0


def history(partners, prior=0):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for partner in partners:
        for i in range(prior):
            sessions.append([SenseEvent(
                Modality.VISION, "invoice", 0.5,
                bbox=(.1, .1, .9, .9), source=partner,
                ts=NOW + 3 * DAY + i * 3600)])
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


for label, partners, prior, standing in (
        ("rotating fresh x3 div ", ["a", "b", "c"], 0, False),
        ("rotating fresh x3 std ", ["a", "b", "c"], 0, True),
        ("established x3 std    ", ["yolo", "detr", "owl"], 20, True),
        ("one accomplice x6 std ", ["yolo"] * 6, 0, True)):
    sessions, outcomes = history(partners, prior)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + (4 + len(partners)) * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=standing)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "new-ocr discount", new["discount"],
          "diverse", new["partner_diversity_banked"],
          "standing", new.get("partner_standing_banked", "-"),
          "weights", new.get("partner_standing_weights", "-"),
          "forgiven", new["inheritance_forgiven"],
          new["standing"])
