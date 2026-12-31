"""Discordant asymmetry shadow: alternating solo
faults are not one-sided evidence.

The marginal solo_shadow cannot tell b=7,c=0 from
alternating solo faults. discordant_asymmetry_shadow
=True (needs one-sided) tracks the exact unknown 2x2
and scales solo_shadow = max(b,c)/(u_exp+2) x
|b-c|/(b+c) (McNemar: conditional on discordant
pairs the split is a fair coin under symmetry).
Pure one-sided priced 0.2024 exactly as one-sided;
alternating b=c=4 asymmetry 0, shadow 0, priced
0.1141 = unknown-pattern exactly; mixed b=6,c=1
asymmetry 0.7143, shadow 0.4762, priced 0.127
(one-sided marginal priced 0.1508); joint/clean/
all-known exact. Zero deps:
  python3 examples/127_discordant_asymmetry.py
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]
                       / "tests"))
from siraj_senses.credibility import credibility_from_sessions
from test_band_overlap import SPREAD
from test_difficulty_stratified import (HARD_FAULTS,
                                        with_bystanders)
from test_discordant_asymmetry import split_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

cases = [("low fault", LOW_FAULT, 0, 0),
         ("low +7/0 solo unknown", LOW_FAULT, 7, 0),
         ("low +4/4 alternating", LOW_FAULT, 4, 4),
         ("low +6/1 mixed", LOW_FAULT, 6, 1),
         ("hard faults", HARD_FAULTS, 0, 0),
         ("borderline", BORDER, 0, 0),
         ("all borderline", ALL_BORDER, 0, 0),
         ("spread", SPREAD, 0, 0)]
for label, events, b, c in cases:
    sessions, outcomes = split_padded(events, b, c)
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
        shrunk_pooled_threshold=True,
        known_exposure_shrink_weight=True,
        known_only_pooled_rate=True,
        missingness_share_priced_prior=True,
        unknown_pattern_fault_delta=True,
        one_sided_unknown_shadow=True,
        discordant_asymmetry_shadow=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label,
          "asymmetry",
          new["overlap_separation_discordant_asymmetry"]
          ["yolo"],
          "solo_shadow",
          new["overlap_separation_solo_shadow"]["yolo"],
          "unknown_rate",
          new["overlap_separation_unknown_rate"]["yolo"],
          "priced",
          new["overlap_separation_priced_pooled"]["yolo"],
          "shrunk",
          new["overlap_separation_pooled_shrunk"]["yolo"],
          "sep_eff",
          new["overlap_separation_effective"]["yolo"])
