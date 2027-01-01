"""Transition Anderson-Darling certificate:
report A^2 = -5 - (1/5) sum (2i-1)[ln Phi(z_i)
+ ln(1-Phi(z_{6-i}))] on the five log-eps
crossings standardized by mean/sample sd, beside
Shapiro-Francia W', pricing unchanged. Off is
transition Shapiro-Francia exactly."""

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
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_transition_skew import TS
from test_unknown_pattern_delta import fault_padded

TK = dict(TS, wide_window_skew_certificate=True,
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
K = "overlap_separation_transition_anderson_darling"
D = "overlap_separation_transition_shapiro_francia"
W = "overlap_separation_transition_width"
P = "overlap_separation_priced_pooled"


class TransitionAndersonDarlingCertificate(unittest.TestCase):
    def test_off_by_default_split_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes,
                      **{k: v for k, v in TK.items()
                         if k != "transition_anderson_"
                                 "darling_certificate"})
        self.assertEqual(new[D]["yolo"], 0.9611)
        self.assertEqual(new[W]["yolo"], 0.5759)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(K, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **TK)
            self.assertTrue(
                report["transition_anderson_darling_certificate"])
            self.assertEqual(new[K]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_a2_values_pricing_unchanged(self):
        for b, c, r, priced in (
                (3, 0, 0.2059, 0.0644),
                (6, 1, 0.206, 0.0875),
                (3, 1, 0.206, 0.0556),
                (2, 1, 0.206, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TK)
            self.assertEqual(new[K]["yolo"], r)
            self.assertEqual(new[P]["yolo"], priced)
            self.assertGreater(new[K]["yolo"], 0.2)
            self.assertLess(new[K]["yolo"], 0.21)

    def test_a2_rises_with_sharpness(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[K]["yolo"], 0.2066)
        self.assertEqual(new[W]["yolo"], 0.2424)
        self.assertEqual(new[P]["yolo"], 0.1918)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[K]["yolo"], 0.2059)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # A^2 rises with sharpness (razor
        # highest), like correlation lenses.
        sessions, outcomes = split_padded(LOW_FAULT, 15, 1)
        _, razor = run_(sessions, outcomes, **TK)
        self.assertEqual(razor[K]["yolo"], 0.2069)
        self.assertEqual(razor[W]["yolo"], 0.0643)
        self.assertGreater(razor[K]["yolo"],
                           new[K]["yolo"])

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[K]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_a2_rises_in_b_holding_c(self):
        points, priced = [], []
        for b in (3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **TK)
            points.append(new[K]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(points, [0.206, 0.2061, 0.2069])
        self.assertEqual(priced, [0.0556, 0.1163, 0.2576])

    def test_a2_independently_by_bisection(self):
        # Independent path: bisect eta(eps) = t on
        # (0, p/q) for t in {.25, .5, 1, 2, 4}, then
        # Anderson-Darling A^2 standardized.
        import math
        from siraj_senses.credibility import _beta_cdf_half
        for b, c in ((3, 0), (6, 1), (20, 10), (2, 1)):
            m = b + c
            pu = 1.0 - _beta_cdf_half(1 + b, 1 + c)
            log_beta = (math.lgamma(b + 1) + math.lgamma(c + 1)
                        - math.lgamma(m + 2))
            k = math.exp(-m * math.log(2.0) - log_beta)
            p, q, r = 2 * pu - 1, 2 * pu - 1 + k, k - 1
            gamma = 2 * pu * k
            eta = lambda e: (e * gamma
                             / ((1 + r * e) * (p - q * e)))
            crosses = []
            for t in (0.25, 0.5, 1.0, 2.0, 4.0):
                lo, hi = 1e-12, p / q - 1e-12
                for _ in range(200):
                    mid = (lo + hi) / 2.0
                    if eta(mid) < t:
                        lo = mid
                    else:
                        hi = mid
                crosses.append((lo + hi) / 2.0)
                self.assertAlmostEqual(eta(crosses[-1]), t,
                                       delta=1e-6)
            xs = sorted(math.log(e) for e in crosses)
            mx = sum(xs) / 5.0
            sd = math.sqrt(sum((x - mx) ** 2
                               for x in xs) / 4.0)
            phi = [0.5 * (1.0 + math.erf(
                (x - mx) / sd / math.sqrt(2.0)))
                for x in xs]
            r = (-5.0 - sum((2 * i + 1) * (
                math.log(phi[i])
                + math.log(1.0 - phi[4 - i]))
                for i in range(5)) / 5.0)
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TK)
            self.assertAlmostEqual(new[K]["yolo"], r,
                                   delta=2e-3)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **TK)
            self.assertEqual(new[K]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **TK)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **TK)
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
                **dict(TK, transition_anderson_darling_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in TK.items()
                        if k != "transition_shapiro_"
                                "francia_certificate"},
                       transition_anderson_darling_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"transition_anderson_darling_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"transition_anderson_darling_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
