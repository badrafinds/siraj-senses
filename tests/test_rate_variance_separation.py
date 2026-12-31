"""Rate-variance-priced separation: sep=1 on near-zero
rates is weak evidence, however many events saw it."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_double_fault import bloc_with_faults
from test_evidence_separation import EV
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

RV = dict(EV, rate_variance_priced_separation=True)


class RateVariancePricedSeparation(unittest.TestCase):
    def test_off_by_default_evidence_unchanged(self):
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.596)
        self.assertNotIn("overlap_separation_n_info", new)

    def test_separated_bands_priced_by_rate_mass(self):
        # HARD_FAULTS: rates 0 vs 0.375, mass 0.375,
        # factor 0.375/0.475 = 0.7895, n_h 4 -> n_info
        # 3.1579, sep_eff 0.6122 < evidence 0.6667,
        # w 0.3878, raw 1.2673; split floor holds 1.5.
        sessions, outcomes = with_bystanders(HARD_FAULTS)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **RV)
        self.assertTrue(
            report["rate_variance_priced_separation"])
        self.assertEqual(
            new["overlap_separation"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_separation_n_h"]["yolo"], 4.0)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            3.1579)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.6122)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.3878)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 1.2673)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5)

    def test_thin_low_mass_collapses_hardest(self):
        # BORDER: low rate mass on thin bands -- n_h
        # 1.6667 -> n_info 0.6854, sep 0.4318 -> eff
        # 0.1102 (evidence alone gave 0.1963), w 0.9449,
        # raw 0.4014 floored at split 0.425.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            0.6854)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.1102)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.9449)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.4014)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]["yolo"])

    def test_spread_blends_harder_than_evidence_alone(self):
        # SPREAD: n_h 3.2143 -> n_info 2.4321, sep 0.603
        # -> eff 0.3309 < 0.3717, w 0.7518 > 0.7212,
        # expected 1.596 -> 1.5965 toward pooled 1.6.
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            2.4321)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.3309)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.7518)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5965)
        self.assertEqual(new["overlap_rho"]["yolo"], 0.4043)

    def test_identical_and_all_borderline_unchanged(self):
        # sep 0 stays 0 whatever the mass; o=1 pooled.
        sessions, outcomes = with_bystanders(EASY_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            3.0769)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            0.7692)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         0.6667)

    def test_no_known_difficulty_untouched(self):
        # FLAKY: sep 1, n_h 3 -> n_info 2.3077, eff
        # 0.5357 < evidence 0.6; floor holds kish exact.
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"],
            {p: 2.3077
             for p in new["overlap_separation_n_info"]})
        self.assertEqual(
            new["overlap_separation_effective"],
            {p: 0.5357
             for p in new["overlap_separation_effective"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])
        # No known-difficulty events: n_info 0, kish exact.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"],
            {p: 0.0
             for p in new["overlap_separation_n_info"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(EV,
                       rate_variance_priced_separation="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(EV, evidence_weighted_separation=False,
                       rate_variance_priced_separation=True))
        out = dispatch("senses_credibility",
                       {"rate_variance_priced_separation":
                        "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"rate_variance_priced_separation":
                        True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
