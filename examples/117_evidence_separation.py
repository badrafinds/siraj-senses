"""Evidence-weighted separation: thin bands cannot fake
full separation on luck.

Sep from thin bands is noisy -- one band clean by luck
fakes sep 1 and fully protects kish from the pooled
blend. evidence_weighted_separation shrinks sep by
n_h/(n_h+2), n_h the harmonic mean of kish band n_eff
(thinner band dominates): separated crisp sep 1 with
n_eff 4/4 -> sep_eff 0.6667, w 0.3333, raw 1.3 partway
to pooled (split floor holds 1.5); borderline n_eff
5/1 -> n_h 1.6667, sep_eff 0.1963; spread sep 0.603 ->
0.3717, expected 1.596 toward pooled 1.6; identical
bands sep 0 unchanged. Zero deps:
  python3 examples/117_evidence_separation.py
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
        separation_weighted_overlap=True,
        evidence_weighted_separation=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "o", new["overlap_coefficient"]["yolo"],
          "sep", new["overlap_separation"]["yolo"],
          "sep_eff",
          new["overlap_separation_effective"]["yolo"],
          "n_h", new["overlap_separation_n_h"]["yolo"],
          "w", new["overlap_blend_weight"]["yolo"],
          "kish", new["kish_expected"]["yolo"],
          "pooled", new["overlap_pooled_expected"]["yolo"],
          "raw", new["overlap_raw_expected"]["yolo"],
          "expected", new["overlap_expected"]["yolo"],
          "rho", new["overlap_rho"]["yolo"])
