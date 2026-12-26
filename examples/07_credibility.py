"""Journal-driven credibility: senses earn (or lose) trust.

Replay history: an OCR source that keeps conflicting with documents
gets discounted, so its next claim verifies instead of accepting --
while a perfect record never boosts anyone above their own claimed
confidence, and a brand-new source starts neutral. Discount-only
Beta credibility with shrinkage, decay, a per-session anti-farming
cap and a self-agreement guard. Zero dependencies:
    python3 examples/07_credibility.py
"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import EventJournal, Modality, SenseEvent, fuse


def conflict_session():
    return [SenseEvent(Modality.OCR, "text", .95, text="Total 490",
                       source="paddleocr"),
            SenseEvent(Modality.TEXT, "doc", .9, text="Total 4900",
                       source="markitdown")]


def agree_session():
    return [SenseEvent(Modality.VISION, "invoice", .94,
                       bbox=(.1, .1, .9, .9), source="yolo"),
            SenseEvent(Modality.OCR, "text", .98, text="Total 4900",
                       bbox=(.2, .7, .6, .8), source="paddleocr")]


with tempfile.TemporaryDirectory() as tmp:
    journal = EventJournal(f"{tmp}/journal.db")
    for i in range(8):  # paddleocr keeps misreading the total
        journal.record(conflict_session(), session=f"invoice-{i}")
    journal.record_outcome("paddleocr", False,
                           note="human checked: total was 4900")
    report = journal.credibility()
    for s in report["sources"]:
        print(f"{s['source']:12} discount={s['discount']:.3f} "
              f"standing={s['standing']} "
              f"agree={s['agreements']} conflict={s['conflicts']}")
    # At critical stakes the learned discount is what flips the
    # next claim from accept to verify; both conflict sides were
    # debited (fusion cannot know who was wrong), the refuted
    # outcome is why paddleocr sits lower than markitdown.
    clean = fuse(agree_session(), stakes="critical")
    learned = fuse(agree_session(), stakes="critical",
                   credibility=report)
    print(f"\nnext claim score: cold {clean['corroboration'][0]['score']}"
          f" ({clean['routing'][0]['decision']}) -> with history "
          f"{learned['corroboration'][0]['score']} "
          f"({learned['routing'][0]['decision']}) at critical stakes")
    journal.close()
