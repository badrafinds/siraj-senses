"""Transition trimmed L-skewness certificate:
report inner-three (eta .5/1/2) L-skewness of the
five log-eps crossings, extremes zero-weighted
(Elamir & Seheult), beside tau3, pricing unchanged.
Off is transition L-skewness exactly."""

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
          transition_trimmed_l_skewness_certificate=True)
K = "overlap_separation_transition_trimmed_l_skewness"
S4 = "overlap_separation_transition_l_skewness"
W = "overlap_separation_transition_width"
P = "overlap_separation_priced_pooled"


class TransitionTrimmedLSkewnessCertificate(unittest.TestCase):
    def test_off_by_default_l_skewness_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes,
                      **dict(TS,
                             wide_window_skew_certificate=True,
                             transition_kurtosis_certificate=True,
                             transition_l_kurtosis_certificate=True,
                             transition_l_skewness_certificate=True))
        self.assertEqual(new[S4]["yolo"], -0.2073)
        self.assertEqual(new[W]["yolo"], 0.5759)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(K, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **TK)
            self.assertTrue(
                report["transition_trimmed_l_skewness_certificate"])
            self.assertEqual(new[K]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_skewness_values_pricing_unchanged(self):
        for b, c, kurt, priced in (
                (3, 0, -0.1704, 0.0644),
                (6, 1, -0.1705, 0.0875),
                (3, 1, -0.1698, 0.0556),
                (2, 1, -0.1698, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TK)
            self.assertEqual(new[K]["yolo"], kurt)
            self.assertEqual(new[P]["yolo"], priced)

    def test_skewness_separates_sharp_from_coarse(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[K]["yolo"], -0.1714)
        self.assertEqual(new[W]["yolo"], 0.2424)
        self.assertEqual(new[P]["yolo"], 0.1918)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **TK)
        self.assertEqual(new[K]["yolo"], -0.17)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # Trimmed tau3 near-constant -0.17 vs full
        # tau3 -0.21: asymmetry lives in the outer
        # layers; still falls slightly with sharpness.
        sessions, outcomes = split_padded(LOW_FAULT, 15, 1)
        _, razor = run_(sessions, outcomes, **TK)
        self.assertEqual(razor[K]["yolo"], -0.1716)
        self.assertEqual(razor[W]["yolo"], 0.0643)
        self.assertLess(razor[K]["yolo"],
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

    def test_skewness_falls_in_b_holding_c(self):
        points, priced = [], []
        for b in (3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **TK)
            points.append(new[K]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(points, [-0.1698, -0.1708, -0.1716])
        self.assertEqual(priced, [0.0556, 0.1163, 0.2576])

    def test_skewness_independently_by_bisection(self):
        # Independent path: bisect eta(eps) = t on
        # (0, p/q) for t in {0.5, 1, 2} (inner three).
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
            for t in (0.5, 1.0, 2.0):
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
            xs = [math.log(e) for e in crosses]
            b0 = sum(xs) / 3.0
            b1 = (xs[1] / 2.0 + xs[2]) / 3.0
            b2 = xs[2] / 3.0
            kurt = ((6.0 * b2 - 6.0 * b1 + b0)
                    / (2.0 * b1 - b0))
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TK)
            self.assertAlmostEqual(new[K]["yolo"], kurt,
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
                **dict(TK,
                       transition_trimmed_l_skewness_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in TK.items()
                        if k != "transition_l_kurtosis_"
                                "certificate"},
                       transition_l_skewness_certificate=True,
          transition_trimmed_l_skewness_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"transition_trimmed_l_skewness_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"transition_trimmed_l_skewness_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
