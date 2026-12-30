"""Witness diversity: one witness repeated is not many.

seeded_standing prices a partner's history by substance, but
corroborated substance paid 1.0 whoever the witness was -- a
sockpuppet pair corroborating each other 20 times manufactures
full substance for both. Dependent witnesses inflate confidence
(Bovens & Hartmann 2003; Kish's design effect for correlated
observations). witness_diversity=True splits a corroborated
session's substance across its distinct-modality witnesses and
decays each slice by that witness's repeat count (first x1,
second x0.5, then floored at the solo rate x0.25, so a genuine
two-sense rig still progresses). Same-witness x20 now weighs
0.7778 and stalls; varied witnesses pay full and clear. Zero
deps:
  python3 examples/98_witness_diversity.py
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
            witness = ("witness-" + partner if kind == "same"
                       else f"witness-{partner}-{i}")
            sessions.append([
                SenseEvent(Modality.VISION, "invoice", 0.5,
                           bbox=(.1, .1, .9, .9),
                           source=partner, ts=ts),
                SenseEvent(Modality.OCR, "text", 0.84,
                           text="Total 4900",
                           bbox=(.2, .7, .6, .8),
                           source=witness, ts=ts)])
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


for label, kind, prior, witness in (
        ("same-witness x20 seeded ", "same", 20, False),
        ("same-witness x20 witness", "same", 20, True),
        ("varied x20 witness      ", "varied", 20, True),
        ("varied x6 witness       ", "varied", 6, True)):
    sessions, outcomes = history(kind, prior)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=witness)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "new-ocr discount", new["discount"],
          "seeded", new["seeded_standing_banked"],
          "witness", new.get("witness_diversity_banked", "-"),
          "weights", new.get("witness_diversity_weights",
                             new["seeded_standing_weights"]),
          "forgiven", new["inheritance_forgiven"],
          new["standing"])
