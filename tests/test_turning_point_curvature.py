"""Turning-point curvature certificate: report
kappa(eps_1), curvature where eta turns elastic, beside
slice kappa, pricing unchanged. Off is elasticity
curvature exactly."""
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
from test_elasticity_curvature import EC
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import padded
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

TC = dict(EC, turning_point_curvature_certificate=True)
S = "overlap_separation_turning_point_curvature"
K = "overlap_separation_elasticity_curvature"
P = "overlap_separation_priced_pooled"


class TurningPointCurvatureCertificate(unittest.TestCase):
    def test_off_by_default_curvature_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **EC)
        self.assertEqual(new[K]["yolo"], 1.2391)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **TC)
            self.assertTrue(
                report["turning_point_curvature_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_turning_values_pricing_unchanged(self):
        for b, c, kappa1, priced in (
                (3, 0, 2.4221, 0.0644),
                (6, 1, 2.5451, 0.0875),
                (3, 1, 1.9215, 0.0556),
                (2, 1, 1.9069, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TC)
            self.assertEqual(new[S]["yolo"], kappa1)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_turns_violently_weak_already_near(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **TC)
        self.assertEqual(new[S]["yolo"], 5.8209)
        self.assertEqual(new[K]["yolo"], 1.2224)
        self.assertEqual(new[P]["yolo"], 0.1918)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **TC)
        self.assertEqual(new[S]["yolo"], 2.0723)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # Inversion: strong evidence has the low slice
        # kappa but the highest turning kappa; weak
        # evidence (2,1) is already near its turn, so
        # turning kappa sits just below slice kappa.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, weak = run_(sessions, outcomes, **TC)
        self.assertLess(weak[S]["yolo"], weak[K]["yolo"])

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **TC)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **TC)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **TC)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_turning_kappa_rises_in_b_holding_c(self):
        points, priced = [], []
        for b in (3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **TC)
            points.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(points, [1.9215, 3.0015, 21.9958])
        self.assertEqual(priced, [0.0556, 0.1163, 0.2576])

    def test_kappa_at_eps1_independently(self):
        # Independent path: eps_1 from its closed form,
        # then central log-difference of eta there.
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
            eps1 = p / (q + math.sqrt(q * gamma))
            eta = lambda e: (e * gamma
                             / ((1 + r * e) * (p - q * e)))
            self.assertAlmostEqual(eta(eps1), 1.0, delta=1e-9)
            h = 1e-4
            kappa1 = ((math.log(eta(eps1 * math.exp(h)))
                       - math.log(eta(eps1 * math.exp(-h))))
                      / (2 * h))
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **TC)
            self.assertAlmostEqual(new[S]["yolo"], kappa1,
                                   delta=2e-3)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **TC)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **TC)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **TC)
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
                **dict(TC,
                       turning_point_curvature_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in TC.items()
                        if k != "elasticity_curvature_"
                                "certificate"},
                       turning_point_curvature_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"turning_point_curvature_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"turning_point_curvature_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
