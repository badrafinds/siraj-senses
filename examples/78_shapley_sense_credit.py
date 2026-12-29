"""Shapley sense credit: which sense actually made the claim?

A corroboration score never says which sense carried it -- a weak
sense riding beside a strong one looks like corroboration while
the claim is silently unimodal. With sense_credit, each claim
carries exact Shapley values over its modality coalitions
(summing to the uncapped score), credit shares, the dominant
sense, riding-along senses under 5% of the credit, and pairwise
cooperation (redundancy priced, synergy never invented).
Zero deps:
  python3 examples/78_shapley_sense_credit.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

for label, vision, ocr, cred in (
        ("both carry it", 0.9, 0.8, None),
        ("flaky ocr rides along", 0.99, 0.8, {"ocr": 0.05})):
    events = [SenseEvent(Modality.VISION, "invoice", vision,
                         bbox=(0, 0, 1, 1)),
              SenseEvent(Modality.OCR, "text", ocr,
                         text="Total: 4,900 DZD",
                         bbox=(0.2, 0.7, 0.6, 0.8))]
    events[1].source = "ocr"
    claim = fuse(events, sense_credit=True,
                 credibility=cred)["corroboration"][0]
    print(f"{label}: score={claim['score']} "
          f"credit={claim['sense_credit']} "
          f"share={claim['credit_share']} "
          f"dominant={claim['dominant_sense']} "
          f"riding_along={claim['riding_along_senses']} "
          f"cooperation={claim['cooperation']}")
