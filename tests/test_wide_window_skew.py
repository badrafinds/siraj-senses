"""Wide-window skew certificate: report
S4 = ln(eps_{eta=4} / eps_1) / ln(eps_1 / eps_{eta=0.25}),
the Hinkley/Kelly widening of Bowley skew, beside S,
pricing unchanged. Off is transition skew exactly."""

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

WS = dict(TS, wide_window_skew_certificate=True)
S = "overlap_separation_wide_window_skew"
SK = "overlap_separation_transition_skew"
W = "overlap_separation_transition_width"
P = "overlap_separation_priced_pooled"


class WideWindowSkewCertificate(unittest.TestCase):
    def test_off_by_default_width_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **TS)
        self.assertEqual(new[SK]["yolo"], 0.7088)
        self.assertEqual(new[W]["yolo"], 0.5759)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **WS)
            self.assertTrue(
                report["wide_window_skew_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_wide_skew_values_pricing_unchanged(self):
        for b, c, skew, priced in (
                (3, 0, 0.5093, 0.0644),
                (6, 1, 0.5085, 0.0875),
                (3, 1, 0.5138, 0.0556),
                (2, 1, 0.5140, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **WS)
            self.assertEqual(new[S]["yolo"], skew)
            self.assertEqual(new[P]["yolo"], priced)

    def test_wide_skew_below_skew_everywhere(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **WS)
        self.assertEqual(new[S]["yolo"], 0.5018)
        self.assertEqual(new[W]["yolo"], 0.2424)
        self.assertEqual(new[P]["yolo"], 0.1918)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **WS)
        self.assertEqual(new[S]["yolo"], 0.5122)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # S4 < S everywhere probed (S ~0.71): asymmetry
        # grows into the tails; strong evidence S4 sits
        # almost exactly at 1/2 while W varies 10x.
        sessions, outcomes = split_padded(LOW_FAULT, 15, 1)
        _, razor = run_(sessions, outcomes, **WS)
        self.assertEqual(razor[S]["yolo"], 0.5001)
        self.assertEqual(razor[W]["yolo"], 0.0643)
        self.assertLess(new[S]["yolo"], 1.0)
        self.assertAlmostEqual(razor[S]["yolo"],
                               new[S]["yolo"], delta=0.015)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **WS)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **WS)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **WS)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_wide_skew_falls_toward_half_in_b_holding_c(self):
        points, priced = [], []
        for b in (3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **WS)
            points.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(points, [0.5138, 0.5063, 0.5001])
        self.assertEqual(priced, [0.0556, 0.1163, 0.2576])

    def test_wide_skew_independently_by_bisection(self):
        # Independent path: bisect eta(eps) = t on
        # (0, p/q) for t in {0.25, 1, 4}, no quadratic.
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
            for t in (0.25, 1.0, 4.0):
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
            skew = (math.log(crosses[2] / crosses[1])
                    / math.log(crosses[1] / crosses[0]))
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **WS)
            self.assertAlmostEqual(new[S]["yolo"], skew,
                                   delta=2e-3)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **WS)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **WS)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **WS)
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
                **dict(WS,
                       wide_window_skew_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in WS.items()
                        if k != "transition_skew_"
                                "certificate"},
                       wide_window_skew_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"wide_window_skew_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"wide_window_skew_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
