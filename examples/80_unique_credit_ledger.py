"""Unique-credit / shared-pool ledger: fair split vs unique proof.

Shapley credit splits a corroboration score fairly between the
senses that made it, but hides how much any one sense uniquely
proves. Two strong senses each get ~half the credit while the
score would barely move if either vanished -- most of it is a
shared pool of redundant overlap no single sense owns. With
sense_credit, each claim now also carries leave-one-sense-out
unique_credit, unique_credit_total, shared_pool (+share), and
shared_pool_dominant when the score is mostly pool: robustness
if the senses are independent, echo if they are not -- the
ledger names the split, routing decides which.
Zero deps:
  python3 examples/80_unique_credit_ledger.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import Modality, SenseEvent, fuse

for label, vision, ocr in (("both strong", 0.9, 0.8),
                           ("both modest", 0.5, 0.5)):
    events = [SenseEvent(Modality.VISION, "invoice", vision,
                         bbox=(0, 0, 1, 1)),
              SenseEvent(Modality.OCR, "text", ocr,
                         text="Total: 4,900 DZD",
                         bbox=(0.2, 0.7, 0.6, 0.8))]
    claim = fuse(events, sense_credit=True)["corroboration"][0]
    print(f"{label}: score={claim['score']} "
          f"shapley={claim['sense_credit']} "
          f"unique={claim['unique_credit']} "
          f"shared_pool={claim['shared_pool']} "
          f"({claim['shared_pool_share']:.0%} of score) "
          f"pool_dominant={claim['shared_pool_dominant']}")
