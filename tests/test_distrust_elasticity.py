"""Distrust elasticity certificate: report eta, the
relative slope of w(eps) at the priced eps=0.1 slice,
beside half-life, pricing unchanged. Off is half-life
exactly."""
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
from test_evidence_half_life import EH
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

DE = dict(EH, distrust_elasticity_certificate=True)
S = "overlap_separation_distrust_elasticity"
H = "overlap_separation_evidence_half_life"
P = "overlap_separation_priced_pooled"


class DistrustElasticityCertificate(unittest.TestCase):
    def test_off_by_default_half_life_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[H]["yolo"], 0.3784)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **DE)
            self.assertTrue(
                report["distrust_elasticity_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_elasticity_values_pricing_unchanged(self):
        for b, c, eta, priced in (
                (3, 0, 0.1338, 0.0644),
                (6, 1, 0.1128, 0.0875),
                (3, 1, 0.453, 0.0556),
                (2, 1, 1.0476, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **DE)
            self.assertEqual(new[S]["yolo"], eta)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_inelastic_large_m_more_elastic(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **DE)
        self.assertEqual(new[S]["yolo"], 0.0155)
        self.assertEqual(new[P]["yolo"], 0.1918)
        # b=20,c=10: eta 0.2263 -- same posterior as
        # b=6,c=1 (eta 0.1128) but twice as elastic at
        # the slice; large m is relatively fragile too.
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **DE)
        self.assertEqual(new[S]["yolo"], 0.2263)
        self.assertEqual(new[P]["yolo"], 0.1719)
        # b=2,c=1 is elastic: eta > 1.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, new = run_(sessions, outcomes, **DE)
        self.assertGreater(new[S]["yolo"], 1.0)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **DE)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **DE)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **DE)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_elasticity_falls_in_b_holding_c(self):
        etas, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **DE)
            etas.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(etas, [0.0, 0.453, 0.071, 0.001])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1163, 0.2576])

    def test_eta_is_log_derivative_at_slice(self):
        # Independent path: central difference of
        # ln w vs ln eps at eps=0.1, not the formula.
        import math
        from siraj_senses.credibility import _beta_cdf_half
        for b, c in ((3, 0), (6, 1), (20, 10), (2, 1)):
            m = b + c
            pu = 1.0 - _beta_cdf_half(1 + b, 1 + c)
            log_beta = (math.lgamma(b + 1) + math.lgamma(c + 1)
                        - math.lgamma(m + 2))
            k = math.exp(-m * math.log(2.0) - log_beta)
            p, q, r = 2 * pu - 1, 2 * pu - 1 + k, k - 1
            w = lambda e: max(0.0, (p - q * e) / (1 + r * e))
            h = 1e-6
            eta_fd = -((math.log(w(0.1 + h))
                        - math.log(w(0.1 - h)))
                       / (math.log(0.1 + h)
                          - math.log(0.1 - h)))
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **DE)
            self.assertAlmostEqual(new[S]["yolo"], eta_fd,
                                   delta=5e-5)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **DE)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **DE)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **DE)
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
                **dict(DE,
                       distrust_elasticity_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in DE.items()
                        if k != "evidence_half_life_"
                                "certificate"},
                       distrust_elasticity_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"distrust_elasticity_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"distrust_elasticity_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
