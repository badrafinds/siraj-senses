"""Transition Anderson-Darling certificate: does the
tail-weighted lens side with correlation or Wilk?

transition_anderson_darling_certificate=True (needs
transition Shapiro-Francia certificate) reports A^2,
Anderson-Darling (1952/54) statistic on the five
log-eps crossings (eta .25/.5/1/2/4) standardized by
mean and sample sd. Beside W', pricing unchanged,
m>=3 floor. b=3,c=0 0.2059 priced 0.0644; b=7,c=0
0.2066; b=6,c=1 0.2060; b=20,c=10 0.2059; b=2,c=1
0.2060; b=15,c=1 0.2069 -- A^2 ~ 0.206 near-constant
and rises with sharpness (razor highest), agreeing
with the correlation lenses against Wilk. Zero deps:
  python3 examples/154_transition_anderson_darling.py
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
         ("low +1/0 solo unknown", LOW_FAULT, 1, 0),
         ("low +3/0 solo unknown", LOW_FAULT, 3, 0),
         ("low +7/0 solo unknown", LOW_FAULT, 7, 0),
         ("low +2/1 small split", LOW_FAULT, 2, 1),
         ("low +20/10 big split", LOW_FAULT, 20, 10),
         ("low +4/4 alternating", LOW_FAULT, 4, 4),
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
        discordant_asymmetry_shadow=True,
        exact_sign_evidence_shadow=True,
        mid_p_sign_evidence_shadow=True,
        prior_sensitivity_sign_shadow=True,
        epsilon_contamination_sign_shadow=True,
        contamination_breakdown_certificate=True,
        maximum_bias_area_shadow=True,
        gross_error_sensitivity_certificate=True,
        evidence_half_life_certificate=True,
        distrust_elasticity_certificate=True,
        unit_elastic_point_certificate=True,
        elasticity_curvature_certificate=True,
        turning_point_curvature_certificate=True,
        transition_width_certificate=True,
        transition_skew_certificate=True,
        wide_window_skew_certificate=True,
        transition_kurtosis_certificate=True,
        transition_l_kurtosis_certificate=True,
        transition_l_skewness_certificate=True,
        transition_trimmed_l_skewness_certificate=True,
        transition_l_ratio_diagram_gap_certificate=True,
        transition_asymmetric_trim_split_certificate=True,
        transition_l_cv_certificate=True,
        transition_tau5_certificate=True,
        transition_filliben_ppcc_certificate=True,
        transition_shapiro_wilk_certificate=True,
        transition_shapiro_francia_certificate=True,
        transition_anderson_darling_certificate=True)
    new = next(s for s in report["sources"]
               if s["source"] == "new-ocr")
    print(label,
          "asymmetry",
          new["overlap_separation_discordant_asymmetry"]
          ["yolo"],
          "sign_evidence",
          new["overlap_separation_sign_evidence"]["yolo"],
          "mid_p",
          new["overlap_separation_mid_p_sign_evidence"]["yolo"],
          "robust_w",
          new["overlap_separation_prior_sensitivity_"
              "sign_evidence"]["yolo"],
          "prior_gap",
          new["overlap_separation_prior_gap"]["yolo"],
          "contaminated_w",
          new["overlap_separation_epsilon_"
              "contamination_sign_evidence"]["yolo"],
          "contamination_gap",
          new["overlap_separation_contamination_gap"]
          ["yolo"],
          "breakdown_eps_star",
          new["overlap_separation_contamination_"
              "breakdown"]["yolo"],
          "max_bias_area_w",
          new["overlap_separation_maximum_bias_area"]
          ["yolo"],
          "max_bias_gap",
          new["overlap_separation_maximum_bias_gap"]
          ["yolo"],
          "gross_error_gamma",
          new["overlap_separation_gross_error_"
              "sensitivity"]["yolo"],
          "evidence_half_life_eps",
          new["overlap_separation_evidence_"
              "half_life"]["yolo"],
          "distrust_elasticity_eta",
          new["overlap_separation_distrust_"
              "elasticity"]["yolo"],
          "unit_elastic_eps1",
          new["overlap_separation_unit_elastic_"
              "point"]["yolo"],
          "elasticity_curvature_kappa",
          new["overlap_separation_elasticity_"
              "curvature"]["yolo"],
          "turning_point_curvature_kappa1",
          new["overlap_separation_turning_point_"
              "curvature"]["yolo"],
          "transition_width_W",
          new["overlap_separation_transition_"
              "width"]["yolo"],
          "transition_skew_S",
          new["overlap_separation_transition_"
              "skew"]["yolo"],
          "wide_window_skew_S4",
          new["overlap_separation_wide_window_"
              "skew"]["yolo"],
          "transition_kurtosis_K",
          new["overlap_separation_transition_"
              "kurtosis"]["yolo"],
          "transition_l_kurtosis_tau4",
          new["overlap_separation_transition_l_"
              "kurtosis"]["yolo"],
          "transition_l_skewness_tau3",
          new["overlap_separation_transition_l_"
              "skewness"]["yolo"],
          "transition_trimmed_l_skewness_tau3trim",
          new["overlap_separation_transition_"
              "trimmed_l_skewness"]["yolo"],
          "transition_l_ratio_diagram_gap_G",
          new["overlap_separation_transition_"
              "l_ratio_diagram_gap"]["yolo"],
          "transition_asymmetric_trim_split_D",
          new["overlap_separation_transition_"
              "asymmetric_trim_split"]["yolo"],
          "transition_l_cv_tau",
          new["overlap_separation_transition_l_cv"]
          ["yolo"],
          "transition_tau5",
          new["overlap_separation_transition_tau5"]
          ["yolo"],
          "transition_filliben_ppcc_r",
          new["overlap_separation_transition_"
              "filliben_ppcc"]["yolo"],
          "transition_shapiro_wilk_W",
          new["overlap_separation_transition_"
              "shapiro_wilk"]["yolo"],
          "transition_shapiro_francia_Wp",
          new["overlap_separation_transition_"
              "shapiro_francia"]["yolo"],
          "transition_anderson_darling_A2",
          new["overlap_separation_transition_"
              "anderson_darling"]["yolo"],
          "solo_shadow",
          new["overlap_separation_solo_shadow"]["yolo"],
          "priced",
          new["overlap_separation_priced_pooled"]["yolo"],
          "shrunk",
          new["overlap_separation_pooled_shrunk"]["yolo"],
          "sep_eff",
          new["overlap_separation_effective"]["yolo"])
