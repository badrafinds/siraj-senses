"""No reputation without unique proof: echo cannot farm trust.

By default journal credibility pays every agreeing source the full
claim score, so two strong senses each bank ~0.98 for a claim
either alone nearly proves -- reputation from the shared pool.
unique_proof=True pays only leave-one-sense-out unique credit on
agreement (shared pool earns nothing) and debits conflicts by
Shapley share: praise needs unique proof, blame needs only your
share of the claim. Verified outcomes still pay in full.
Zero deps:
  python3 examples/83_unique_proof_reputation.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses import Modality, SenseEvent

NOW = 1_800_000_000.0
session = [SenseEvent(Modality.VISION, "invoice", 0.9,
                      bbox=(0.1, 0.1, 0.9, 0.9), source="yolo",
                      ts=NOW),
           SenseEvent(Modality.OCR, "text", 0.8, text="Total 4900",
                      bbox=(0.2, 0.7, 0.6, 0.8),
                      source="paddleocr", ts=NOW)]
for label, dial in (("default   ", False), ("unique    ", True)):
    report = credibility_from_sessions(
        [session] * 10, now=NOW, unique_proof=dial)
    banked = {s["source"]: s["agreements"]
              for s in report["sources"]}
    print(f"{label} 10 echo sessions bank: {banked}")
