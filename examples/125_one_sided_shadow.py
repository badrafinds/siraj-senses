"""One-sided unknown shadow: solo faulting with a
clean partner prices above the flat prior.

u_a x u_b prices only joint unknown faults; a sense
faulting alone in the unknown band is discordant-pair
evidence (McNemar) the shadow already holds.
one_sided_unknown_shadow=True (needs unknown-pattern)
prices priced_unknown = max(0.1, unknown_rate,
0.5 x solo_shadow), solo_shadow = max(u_a, u_b) /
(u_exp + 2) x partner-clean share. Low-fault +7
unknown solo faults: solo_shadow 0.7778, priced
0.2024, shrunk 0.1796, t capped 0.1 (unknown-pattern
alone priced 0.0579; joint equivalent 0.3968, so
solo costs half-weight, never joint); clean +63
padding keeps the floor exactly (priced 0.0915);
all-known exact. Zero deps:
  python3 examples/125_one_sided_shadow.py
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

def padded(events, pad, mode):
    sessions, outcomes = with_bystanders(events)
    for i in range(pad):
        ts = NOW + 4.5 * DAY + 1800 + i * 60
        for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
            verified = (mode == "clean" or
                        (mode == "solo" and
                         src != "bloc-ocr-yolo"))
            outcomes.append({"source": src,
                             "verified": verified,
                             "weight": 1.0, "ts": ts})
    return sessions, outcomes


cases = [("low fault", LOW_FAULT, 0, "clean"),
         ("low +63 clean unknown", LOW_FAULT, 63, "clean"),
         ("low +7 solo unknown", LOW_FAULT, 7, "solo"),
         ("low +63 solo unknown", LOW_FAULT, 63, "solo"),
         ("low +7 joint unknown", LOW_FAULT, 7, "joint"),
         ("hard faults", HARD_FAULTS, 0, "clean"),
         ("borderline", BORDER, 0, "clean"),
         ("all borderline", ALL_BORDER, 0, "clean"),
         ("spread", SPREAD, 0, "clean")]
for label, events, pad, mode in cases:
    sessions, outcomes = padded(events, pad, mode)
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
        one_sided_unknown_shadow=True)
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
          "unknown_rate",
          new["overlap_separation_unknown_rate"]["yolo"],
          "solo_shadow",
          new["overlap_separation_solo_shadow"]["yolo"],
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
