"""Separation-weighted overlap: identical crisp bands are
theatre, separated bands keep kish.

Overlap prices shared membership, not whether band rates
differ. separation_weighted_overlap adds sep =
|r_easy - r_hard| / (r_easy + r_hard) on kish per-event
band rates and blends with w = 1 - (1-o) x sep instead of
o: identical crisp bands (easy faults, sep 0) raw-blend to
pooled 1.6 exactly, capped at stratified 1.3333;
separated crisp bands (hard faults, sep 1) keep kish 1.5;
spread faults sep 0.603, w 0.5478, expected 1.5935 toward
pooled 1.6. Zero deps:
  python3 examples/116_separation_overlap.py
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
        band_overlap_blend=True,
        separation_weighted_overlap=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "o", new["overlap_coefficient"]["yolo"],
          "sep", new["overlap_separation"]["yolo"],
          "w", new["overlap_blend_weight"]["yolo"],
          "kish", new["kish_expected"]["yolo"],
          "pooled", new["overlap_pooled_expected"]["yolo"],
          "raw", new["overlap_raw_expected"]["yolo"],
          "expected", new["overlap_expected"]["yolo"],
          "rho", new["overlap_rho"]["yolo"])
