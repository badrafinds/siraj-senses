"""Prior-sensitivity sign shadow: mid-p w is a uniform-
prior posterior in disguise; price by the min over a
symmetric Beta(a, a) prior class, report the gap."""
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
from test_mid_p_sign_evidence import MP
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

PS = dict(MP, prior_sensitivity_sign_shadow=True)
W = "overlap_separation_prior_sensitivity_sign_evidence"
G = "overlap_separation_prior_gap"
P = "overlap_separation_priced_pooled"


class PriorSensitivitySignShadow(unittest.TestCase):
    def test_off_by_default_mid_p_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[P]["yolo"], 0.0899)
        self.assertNotIn(W, new)
        self.assertNotIn(G, new)

    def test_floor_below_three_exact(self):
        for b, w, priced in ((1, 0.0, 0.0264), (2, 0.5, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, 0)
            report, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
            self.assertTrue(report["prior_sensitivity_sign_shadow"])
            self.assertEqual(new[W]["yolo"], w)
            self.assertEqual(new[G]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_small_counts_discounted_by_sceptical_prior(self):
        # b=3,c=0: Jeffreys 0.9337, uniform/mid-p 0.875,
        # Beta(2,2) 0.7812 prices; gap 0.1525 reported.
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(
            new["overlap_separation_mid_p_sign_evidence"]["yolo"],
            0.875)
        self.assertEqual(new[W]["yolo"], 0.7812)
        self.assertEqual(new[G]["yolo"], 0.1525)
        self.assertEqual(new["overlap_separation_solo_shadow"]["yolo"],
                         0.4687)
        self.assertEqual(new[P]["yolo"], 0.0814)
        # b=2,c=1: w 0.3125 vs mid-p 0.375, gap 0.1119.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[W]["yolo"], 0.3125)
        self.assertEqual(new[G]["yolo"], 0.1119)

    def test_pure_seven_and_mixed(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[W]["yolo"], 0.9785)
        self.assertEqual(new[G]["yolo"], 0.0185)
        self.assertEqual(new["overlap_separation_solo_shadow"]["yolo"],
                         0.7611)
        self.assertEqual(new[P]["yolo"], 0.1982)
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[W]["yolo"], 0.8906)
        self.assertEqual(new[G]["yolo"], 0.0589)
        self.assertEqual(new[P]["yolo"], 0.114)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[W]["yolo"], 0.9199)
        self.assertEqual(new[G]["yolo"], 0.0141)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[W]["yolo"], 0.0)
        self.assertEqual(new[G]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        weights, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
            weights.append(new[W]["yolo"]); priced.append(new[P]["yolo"])
        self.assertEqual(weights, [0.0, 0.5469, 0.9346, 0.9993])
        self.assertEqual(priced, [0.0401, 0.0556, 0.1382, 0.2583])

    def test_robust_never_above_mid_p_and_gap_shrinks(self):
        gaps = []
        for b, c in ((3, 0), (6, 1), (20, 10)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
            self.assertLessEqual(
                new[W]["yolo"],
                new["overlap_separation_mid_p_sign_evidence"]["yolo"])
            gaps.append(new[G]["yolo"])
        self.assertEqual(gaps, sorted(gaps, reverse=True))

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159), (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125), (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
            self.assertEqual(new[W]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
            self.assertEqual(new["overlap_separation_effective"]["yolo"],
                             0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **PS)
        self.assertEqual(new["overlap_expected"], new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        base = dict(whitewash_guard=True, inheritance_forgiveness=True,
                    partner_diversity=True, partner_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(sessions, outcomes, **base,
                **dict(PS, prior_sensitivity_sign_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(sessions, outcomes, **base,
                **dict({k: v for k, v in PS.items()
                        if k != "mid_p_sign_evidence_shadow"},
                       prior_sensitivity_sign_shadow=True))
        out = dispatch("senses_credibility",
                       {"prior_sensitivity_sign_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"prior_sensitivity_sign_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
