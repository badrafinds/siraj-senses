"""Elasticity curvature certificate: report kappa =
d ln eta / d ln eps at eps=0.1, beside unit-elastic
point, pricing unchanged. Off is unit-elastic exactly."""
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
from test_unit_elastic_point import UE
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

EC = dict(UE, elasticity_curvature_certificate=True)
S = "overlap_separation_elasticity_curvature"
U = "overlap_separation_unit_elastic_point"
P = "overlap_separation_priced_pooled"


class ElasticityCurvatureCertificate(unittest.TestCase):
    def test_off_by_default_unit_elastic_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **UE)
        self.assertEqual(new[U]["yolo"], 0.3486)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **EC)
            self.assertTrue(
                report["elasticity_curvature_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_curvature_values_pricing_unchanged(self):
        for b, c, kappa, priced in (
                (3, 0, 1.2391, 0.0644),
                (6, 1, 1.232, 0.0875),
                (3, 1, 1.4042, 0.0556),
                (2, 1, 1.9524, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **EC)
            self.assertEqual(new[S]["yolo"], kappa)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_and_large_m_and_convexity(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[S]["yolo"], 1.2224)
        self.assertEqual(new[P]["yolo"], 0.1918)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[S]["yolo"], 1.2531)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # kappa > 1 everywhere probed: eta convex in
        # log-log, slice eta understates nearby growth.
        for b, c in ((3, 0), (7, 0), (6, 1), (20, 10),
                     (2, 1), (3, 1)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **EC)
            self.assertGreater(new[S]["yolo"], 1.0)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_kappa_falls_in_b_holding_c(self):
        points, priced = [], []
        for b in (3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **EC)
            points.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(points, [1.4042, 1.2259, 1.2222])
        self.assertEqual(priced, [0.0556, 0.1163, 0.2576])

    def test_kappa_is_log_derivative_independently(self):
        # Independent path: central log-difference of
        # eta(eps) from p/q/r, not the closed form.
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
            h = 1e-4
            kappa = ((math.log(eta(0.1 * math.exp(h)))
                      - math.log(eta(0.1 * math.exp(-h))))
                     / (2 * h))
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **EC)
            self.assertAlmostEqual(new[S]["yolo"], kappa,
                                   delta=2e-3)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **EC)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **EC)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **EC)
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
                **dict(EC,
                       elasticity_curvature_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in EC.items()
                        if k != "unit_elastic_point_"
                                "certificate"},
                       elasticity_curvature_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"elasticity_curvature_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"elasticity_curvature_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
