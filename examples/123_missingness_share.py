"""Missingness-share priced prior: unknown padding
now costs relief instead of being excluded free.

pooled_known is complete-case: if unknown events are
where the pair faults unobserved, exclusion biases it
low. missingness_share_priced_prior=True (needs
known_only) is pattern-mixture pricing: unknown
share s, priced = (1-s) x pooled_known + s x 0.1
prior. Low-fault +63 unknown: s 0.8986, priced
0.0915, shrunk/t 0.0934 (known-only stayed 0.0346),
n_info 1.058, sep_eff 0.346; all-known s=0 is
known-only exactly. Zero deps:
  python3 examples/123_missingness_share.py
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

def padded(events, pad):
    sessions, outcomes = with_bystanders(events)
    for i in range(pad):
        ts = NOW + 4.5 * DAY + 1800 + i * 60
        for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
            outcomes.append({"source": src,
                             "verified": True,
                             "weight": 1.0, "ts": ts})
    return sessions, outcomes


cases = [("low fault", LOW_FAULT, 0),
         ("low +63 unknown", LOW_FAULT, 63),
         ("hard faults", HARD_FAULTS, 0),
         ("borderline", BORDER, 0),
         ("all borderline", ALL_BORDER, 0),
         ("spread", SPREAD, 0)]
for label, events, pad in cases:
    sessions, outcomes = padded(events, pad)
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
        missingness_share_priced_prior=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label, "o", new["overlap_coefficient"]["yolo"],
          "sep", new["overlap_separation"]["yolo"],
          "sep_eff",
          new["overlap_separation_effective"]["yolo"],
          "n_h", new["overlap_separation_n_h"]["yolo"],
          "known",
          new["overlap_separation_known_exposure"]["yolo"],
          "known_rate",
          new["overlap_separation_pooled_known"]["yolo"],
          "unknown_share",
          new["overlap_separation_unknown_share"]["yolo"],
          "priced",
          new["overlap_separation_priced_pooled"]["yolo"],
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
