"""Seeded standing: presence is not substance.

partner_standing prices a partner by its independent prior
sessions, but solo appearances are cheap talk: pre-seed a
sockpuppet with 20 of them and it arrives "established" at
0.913. seeded_standing=True weights each independent session
by what it cost the partner -- distinct-modality corroboration
1.0, a contradicted session 0.5 (survived scrutiny), solo or
untested presence 0.25 -- with the standing formula unchanged
on the weighted count. Seeding the same weight now costs 4x
the sessions, the 1/3 floor still lets a genuinely new partner
progress, and substance earned beside the candidate or after
the fact launders nothing. Zero deps:
  python3 examples/96_seeded_standing.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

DAY, NOW = 86400.0, 1_800_000_000.0
PARTNERS = ("yolo", "detr", "owl")


def history(kind, prior):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for partner in PARTNERS:
        for i in range(prior):
            ts = NOW + 3 * DAY + i * 3600
            session = [SenseEvent(
                Modality.VISION, "invoice", 0.5,
                bbox=(.1, .1, .9, .9), source=partner, ts=ts)]
            if kind == "corroborated":
                session.append(SenseEvent(
                    Modality.OCR, "text", 0.84, text="Total 4900",
                    bbox=(.2, .7, .6, .8),
                    source="witness-" + partner, ts=ts))
            sessions.append(session)
    for i, partner in enumerate(PARTNERS):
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


for label, kind, prior, seeded in (
        ("solo-seeded x20 standing", "solo", 20, False),
        ("solo-seeded x20 seeded  ", "solo", 20, True),
        ("corroborated x20 seeded ", "corroborated", 20, True),
        ("corroborated x5 seeded  ", "corroborated", 5, True)):
    sessions, outcomes = history(kind, prior)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=seeded)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "new-ocr discount", new["discount"],
          "standing", new["partner_standing_banked"],
          "seeded", new.get("seeded_standing_banked", "-"),
          "weights", new.get("seeded_standing_weights",
                             new["partner_standing_weights"]),
          "forgiven", new["inheritance_forgiven"],
          new["standing"])
