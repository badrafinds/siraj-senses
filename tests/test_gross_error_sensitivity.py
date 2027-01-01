"""Gross-error sensitivity certificate: report
gamma = -w'(0) = 2 P_U K beside area + eps*, pricing
unchanged. Off is maximum-bias area exactly."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_discordant_asymmetry import split_padded
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import padded
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_maximum_bias_area import MB
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

GE = dict(MB, gross_error_sensitivity_certificate=True)
S = "overlap_separation_gross_error_sensitivity"
A = "overlap_separation_maximum_bias_area"
P = "overlap_separation_priced_pooled"


class GrossErrorSensitivityCertificate(unittest.TestCase):
    def test_off_by_default_area_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **MB)
        self.assertEqual(new[A]["yolo"], 0.5924)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **GE)
            self.assertTrue(
                report["gross_error_sensitivity_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_gamma_values_pricing_unchanged(self):
        for b, c, gamma, priced in (
                (3, 0, 0.9375, 0.0644),
                (6, 1, 0.8442, 0.0875),
                (3, 1, 2.0313, 0.0556),
                (2, 1, 2.0625, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **GE)
            self.assertEqual(new[S]["yolo"], gamma)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_and_large_m_locally_fragile(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[S]["yolo"], 0.1245)
        self.assertEqual(new[P]["yolo"], 0.1918)
        # b=20,c=10: gamma 1.6735 > 1 -- a 1% contaminated
        # prior costs >1% of w at the margin, even though
        # its area (0.4914) looks middling.
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[S]["yolo"], 1.6735)
        self.assertGreater(new[S]["yolo"], 1.0)
        self.assertEqual(new[P]["yolo"], 0.1719)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_gamma_peaks_small_m_not_monotone(self):
        gammas, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **GE)
            gammas.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(gammas, [0.0, 2.0313, 0.5515, 0.0083])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1163, 0.2576])

    def test_gamma_matches_finite_difference(self):
        # gamma is -w'(0): check against w(eps) slope at
        # tiny eps via the closed form, independent path.
        import math
        from siraj_senses.credibility import _beta_cdf_half
        for b, c in ((3, 0), (6, 1), (20, 10)):
            m = b + c
            pu = 1.0 - _beta_cdf_half(1 + b, 1 + c)
            log_beta = (math.lgamma(b + 1) + math.lgamma(c + 1)
                        - math.lgamma(m + 2))
            k = math.exp(-m * math.log(2.0) - log_beta)
            p, q, r = 2 * pu - 1, 2 * pu - 1 + k, k - 1
            eps = 1e-6
            w = lambda e: max(0.0, (p - q * e) / (1 + r * e))
            slope = -(w(eps) - w(0.0)) / eps
            self.assertAlmostEqual(slope, 2 * pu * k, places=4)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **GE)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **GE)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        base = dict(whitewash_guard=True,
                    inheritance_forgiveness=True,
                    partner_diversity=True,
                    partner_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict(GE,
                       gross_error_sensitivity_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in GE.items()
                        if k != "maximum_bias_area_shadow"},
                       gross_error_sensitivity_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"gross_error_sensitivity_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"gross_error_sensitivity_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
