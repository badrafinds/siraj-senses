"""Epsilon-contamination sign shadow: the Beta(a, a)
class is polite; Berger-Berliner contamination with
worst q a point mass at theta = 1/2 is not. Price by
min(robust w, eps=0.1 contamination w), report gap."""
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
from test_prior_sensitivity_sign import PS
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

EC = dict(PS, epsilon_contamination_sign_shadow=True)
W = "overlap_separation_epsilon_contamination_sign_evidence"
G = "overlap_separation_contamination_gap"
R = "overlap_separation_prior_sensitivity_sign_evidence"
P = "overlap_separation_priced_pooled"


class EpsilonContaminationSignShadow(unittest.TestCase):
    def test_off_by_default_prior_sensitivity_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[P]["yolo"], 0.0814)
        self.assertNotIn(W, new)
        self.assertNotIn(G, new)

    def test_floor_below_three_exact(self):
        # Unguarded contamination would give b=1,c=0
        # w 0.35; m >= 3 floor keeps one pair at w 0.
        for b, w, priced in ((1, 0.0, 0.0264), (2, 0.5, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, 0)
            report, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
            self.assertTrue(
                report["epsilon_contamination_sign_shadow"])
            self.assertEqual(new[W]["yolo"], w)
            self.assertEqual(new[G]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_small_counts_discounted_past_robust(self):
        # b=3,c=0: robust 0.7812, contamination 0.7763.
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[R]["yolo"], 0.7812)
        self.assertEqual(new[W]["yolo"], 0.7763)
        self.assertEqual(new[G]["yolo"], 0.0049)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]["yolo"],
            0.4658)
        self.assertEqual(new[P]["yolo"], 0.081)
        # b=2,c=1: contamination bites harder, w 0.1786
        # vs robust 0.3125, gap 0.1339 reported.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[W]["yolo"], 0.1786)
        self.assertEqual(new[G]["yolo"], 0.1339)
        self.assertEqual(new[P]["yolo"], 0.0511)

    def test_pure_seven_mixed_and_large_m_discount(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[W]["yolo"], 0.9784)
        self.assertEqual(new[G]["yolo"], 0.0001)
        self.assertEqual(new[P]["yolo"], 0.1982)
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[W]["yolo"], 0.8402)
        self.assertEqual(new[G]["yolo"], 0.0504)
        self.assertEqual(new[P]["yolo"], 0.108)
        # Large m, moderate split: the point prior
        # out-likelihoods the diffuse one, w 0.7596 vs
        # robust 0.9199 -- gap reported, never silent.
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[R]["yolo"], 0.9199)
        self.assertEqual(new[W]["yolo"], 0.7596)
        self.assertEqual(new[G]["yolo"], 0.1602)
        self.assertEqual(new[P]["yolo"], 0.1719)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[W]["yolo"], 0.0)
        self.assertEqual(new[G]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        weights, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
            weights.append(new[W]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(weights, [0.0, 0.4268, 0.9015, 0.9988])
        self.assertEqual(priced, [0.0401, 0.0556, 0.1336, 0.2582])

    def test_never_above_robust_and_gap_is_the_discount(self):
        for b, c in ((3, 0), (2, 1), (6, 1), (20, 10), (4, 4)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
            self.assertLessEqual(new[W]["yolo"], new[R]["yolo"])
            self.assertAlmostEqual(
                new[R]["yolo"] - new[W]["yolo"],
                new[G]["yolo"], places=3)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159), (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
            self.assertEqual(new[W]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"], 0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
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
                       epsilon_contamination_sign_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in EC.items()
                        if k != "prior_sensitivity_sign_shadow"},
                       epsilon_contamination_sign_shadow=True))
        out = dispatch(
            "senses_credibility",
            {"epsilon_contamination_sign_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"epsilon_contamination_sign_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
