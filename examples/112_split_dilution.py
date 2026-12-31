"""Split-dilution correction: interpolation stays in bounds.

soft_band_membership splits a borderline event across the
easy and hard bands, but splitting one event dilutes each
band's product term, so soft expected dips below BOTH
crisp endpoints at the edge (0.375 < easy 0.4 < hard
0.6667) -- an interpolation outside the interval. The
same evidence counted in two bands is perfectly
correlated, not independent. split_dilution_correction
adds the co-membership covariance term sum of w(1-w) x
pooled per-event rate over known-difficulty events (max
at w=0.5, zero far from the edge and for unknown
difficulty), capped so corrected expected never exceeds
the stratified expected. Borderline: +0.05, expected
0.425, between the endpoints again, and crossing the
edge is monotone (0.4 -> 0.425 -> 0.6667) instead of
dipping. Far from the edge it is soft exactly. Zero deps:
  python3 examples/112_split_dilution.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_partner_diversity import DAY, NOW
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

for label, events in (("easy faults", EASY_FAULTS),
                      ("hard faults", HARD_FAULTS),
                      ("borderline", BORDER),
                      ("all borderline", ALL_BORDER)):
    sessions, outcomes = with_bystanders(events)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + 8 * DAY,
        whitewash_guard=True, inheritance_forgiveness=True,
        partner_diversity=True, partner_standing=True,
        seeded_standing=True, witness_diversity=True,
        correlation_ceiling=True,
        dissent_proven_independence=True,
        double_fault_clawback=True,
        expected_coincidence_baseline=True,
        difficulty_stratified_baseline=True,
        soft_band_membership=True,
        split_dilution_correction=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "crisp expected",
          new["difficulty_stratified_expected"]["yolo"],
          "soft", new["soft_band_expected"]["yolo"],
          "correction",
          new["split_dilution_correction"]["yolo"],
          "corrected",
          new["split_dilution_expected"]["yolo"],
          "rho", new["split_dilution_rho"]["yolo"],
          "entropy", new["split_dilution_entropy"]["yolo"])
