"""Evidence half-life certificate: report eps_half,
the prior contamination halving w, beside the Huber
trio, pricing unchanged. Off is gross-error exactly."""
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
from test_gross_error_sensitivity import GE
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

EH = dict(GE, evidence_half_life_certificate=True)
S = "overlap_separation_evidence_half_life"
A = "overlap_separation_maximum_bias_area"
P = "overlap_separation_priced_pooled"


class EvidenceHalfLifeCertificate(unittest.TestCase):
    def test_off_by_default_area_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run_(sessions, outcomes, **GE)
        self.assertEqual(new[A]["yolo"], 0.5924)
        self.assertEqual(
            new["overlap_separation_gross_error_"
                "sensitivity"]["yolo"], 0.9375)
        self.assertEqual(new[P]["yolo"], 0.0644)
        self.assertNotIn(S, new)

    def test_floor_below_m3_exact(self):
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run_(sessions, outcomes, **EH)
            self.assertTrue(
                report["evidence_half_life_certificate"])
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_half_life_values_pricing_unchanged(self):
        for b, c, half, priced in (
                (3, 0, 0.3784, 0.0644),
                (6, 1, 0.4204, 0.0875),
                (3, 1, 0.16, 0.0556),
                (2, 1, 0.0952, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run_(sessions, outcomes, **EH)
            self.assertEqual(new[S]["yolo"], half)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_survives_half_distrust_large_m_not(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[S]["yolo"], 0.8414)
        self.assertGreater(new[S]["yolo"], 0.5)
        self.assertEqual(new[P]["yolo"], 0.1918)
        # b=20,c=10: eps_half 0.2678 -- distrusting 27% of
        # the prior halves it, despite the same posterior
        # as b=6,c=1 (eps_half 0.4204).
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[S]["yolo"], 0.2678)
        self.assertLess(new[S]["yolo"], 0.5)
        self.assertEqual(new[P]["yolo"], 0.1719)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[S]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run_(sessions, outcomes, **EH)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_half_life_monotone_in_b_holding_c(self):
        halves, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run_(sessions, outcomes, **EH)
            halves.append(new[S]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(halves,
                         [0.0, 0.16, 0.5357, 0.9877])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1163, 0.2576])

    def test_eps_half_really_halves_w(self):
        # Independent path: w(eps_half) == w(0)/2 via the
        # closed-form curve, not the certificate formula.
        import math
        from siraj_senses.credibility import _beta_cdf_half
        for b, c in ((3, 0), (6, 1), (20, 10), (2, 1)):
            m = b + c
            pu = 1.0 - _beta_cdf_half(1 + b, 1 + c)
            log_beta = (math.lgamma(b + 1) + math.lgamma(c + 1)
                        - math.lgamma(m + 2))
            k = math.exp(-m * math.log(2.0) - log_beta)
            p, q, r = 2 * pu - 1, 2 * pu - 1 + k, k - 1
            eps_half = p / (2 * q + p * r)
            w = lambda e: max(0.0, (p - q * e) / (1 + r * e))
            self.assertAlmostEqual(w(eps_half), p / 2,
                                   places=10)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **EH)
            self.assertEqual(new[S]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run_(sessions, outcomes, **EH)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run_(sessions, outcomes, **EH)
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
                **dict(EH,
                       evidence_half_life_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in EH.items()
                        if k != "gross_error_sensitivity_"
                                "certificate"},
                       evidence_half_life_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"evidence_half_life_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"evidence_half_life_certificate": True})
        self.assertEqual(out["error"], "bad_request")


def run_(sessions, outcomes, **flags):
    from test_seeded_standing import run
    return run(sessions, outcomes, NOW + 8 * DAY, **flags)


if __name__ == "__main__":
    unittest.main()
