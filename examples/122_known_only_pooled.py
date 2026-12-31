"""Known-only pooled rate: unknown padding cannot
dilute the rate the shrink is priced from.

Known-exposure weights the shrink by ov_n, but
pooled_rate itself still dilutes on unknown clean
events, so shrunk fell 0.0346 -> 0.0224 on +63
padding alone. known_only_pooled_rate=True (needs
known_exposure) prices the shrink from pooled_known,
the same expected-coincidence shrink over
known-difficulty events only -- unknown in neither
numerator nor denominator. Padding invariance exact:
+63 shrunk stays 0.0346 (pooled_known 0.0159,
n_info 1.8739, sep_eff 0.4837); all-known fixtures
match known-exposure exactly. Zero deps:
  python3 examples/122_known_only_pooled.py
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
        known_only_pooled_rate=True)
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
