"""Shrunk-pooled threshold: thin lucky-quiet journals
earn low-fault relief gradually, not at face value.

Pooled-relative pricing trusts pooled_rate at face
value, but pooled from few exposed events is noisy.
Beta-binomial shrinkage: prior strength is pseudo-
trials. shrunk_pooled_threshold=True (needs pooled-
relative) shrinks pooled toward the 0.1 prior,
pooled_shrunk = (exposed x pooled + 2 x 0.1) /
(exposed + 2), t = min(0.1, max(0.02, pooled_shrunk)):
thin low-fault pooled 0.0159/7 exposed -> shrunk
0.0346, n_info 1.8739 sep_eff 0.4837 (face value gave
t 0.02 / 2.3166 / 0.5367, absolute 1.0084 / 0.3352);
borderline pooled 0.05 -> shrunk 0.06; normal journals
shrunk still >= 0.1, capped unchanged; identical
sep 0 unchanged. Zero deps:
  python3 examples/120_shrunk_pooled.py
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
from test_pooled_relative_mass import LOW_FAULT
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

for label, events in (("low fault", LOW_FAULT),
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
        evidence_weighted_separation=True,
        rate_variance_priced_separation=True,
        pooled_relative_mass_threshold=True,
        shrunk_pooled_threshold=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "o", new["overlap_coefficient"]["yolo"],
          "sep", new["overlap_separation"]["yolo"],
          "sep_eff",
          new["overlap_separation_effective"]["yolo"],
          "n_h", new["overlap_separation_n_h"]["yolo"],
          "shrunk",
          new["overlap_separation_pooled_shrunk"]["yolo"],
          "t",
          new["overlap_separation_mass_threshold"]["yolo"],
          "n_info",
          new["overlap_separation_n_info"]["yolo"],
          "w", new["overlap_blend_weight"]["yolo"],
          "raw", new["overlap_raw_expected"]["yolo"],
          "expected", new["overlap_expected"]["yolo"],
          "rho", new["overlap_rho"]["yolo"])
