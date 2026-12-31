"""Band-overlap blend: near-copy bands earn nothing over
pooled pricing.

When most known-difficulty events sit near the easy/hard
edge, the two bands are near-copies and stratification
carries little information, yet kish still prices per-band
rates as if distinct. band_overlap_blend measures the
overlap o = 2 x mean(min(w, 1-w)) over known-difficulty
events (0 crisp, 1 all-borderline) and blends expected
toward pooled: raw = (1-o) x kish + o x pooled, floored
at split expected, capped at stratified. Borderline:
o 0.5, raw 0.4125 floored to split 0.425; spread faults:
o 0.25, kish 1.5857 blends up to 1.5893 toward pooled
1.6; crisp untouched, all-borderline raw is pooled
exactly. Zero deps:
  python3 examples/115_band_overlap.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_partner_diversity import DAY, NOW
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

for label, events in (("easy faults", EASY_FAULTS),
                      ("hard faults", HARD_FAULTS),
                      ("borderline", BORDER),
                      ("all borderline", ALL_BORDER),
                      ("spread", SPREAD)):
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
        split_dilution_correction=True,
        kish_deflated_band_shrink=True,
        band_overlap_blend=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "o", new["overlap_coefficient"]["yolo"],
          "kish", new["kish_expected"]["yolo"],
          "pooled", new["overlap_pooled_expected"]["yolo"],
          "raw", new["overlap_raw_expected"]["yolo"],
          "overlap", new["overlap_expected"]["yolo"],
          "rho", new["overlap_rho"]["yolo"])
