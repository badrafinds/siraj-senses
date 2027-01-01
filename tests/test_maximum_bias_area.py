"""Maximum-bias area shadow: price by the mean of
the maximum-bias curve w(eps) over eps in [0, 1/2],
not the single eps=0.1 slice. Off is breakdown."""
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
from test_contamination_breakdown import BD
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

MB = dict(BD, maximum_bias_area_shadow=True)
A = "overlap_separation_maximum_bias_area"
G = "overlap_separation_maximum_bias_gap"
W = "overlap_separation_epsilon_contamination_sign_evidence"
P = "overlap_separation_priced_pooled"


class MaximumBiasAreaShadow(unittest.TestCase):
    def test_off_by_default_breakdown_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[W]["yolo"], 0.7763)
        self.assertEqual(new[P]["yolo"], 0.081)
        self.assertNotIn(A, new)

    def test_floor_below_m3_exact(self):
        for b, c, area, priced in ((1, 0, 0.0, 0.0264),
                                   (2, 0, 0.5, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **MB)
            self.assertTrue(
                report["maximum_bias_area_shadow"])
            self.assertEqual(new[A]["yolo"], area)
            self.assertEqual(new[G]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_area_values_and_pricing(self):
        for b, c, area, gap, priced in (
                (3, 0, 0.5924, 0.1839, 0.0644),
                (6, 1, 0.6682, 0.172, 0.0875),
                (3, 1, 0.2028, 0.2241, 0.0556),
                (2, 1, 0.0726, 0.106, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MB)
            self.assertEqual(new[A]["yolo"], area)
            self.assertEqual(new[G]["yolo"], gap)
            self.assertEqual(new[P]["yolo"], priced)

    def test_strong_evidence_and_large_m_discount(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
        self.assertEqual(new[A]["yolo"], 0.9458)
        self.assertEqual(new[G]["yolo"], 0.0327)
        self.assertEqual(new[P]["yolo"], 0.1918)
        # b=20,c=10: area w 0.4914 vs eps=0.1 w 0.7596,
        # a stronger large-m discount than eps* suggests.
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
        self.assertEqual(new[A]["yolo"], 0.4914)
        self.assertEqual(new[G]["yolo"], 0.2682)
        self.assertEqual(new[P]["yolo"], 0.1719)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
        self.assertEqual(new[A]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        areas, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MB)
            areas.append(new[A]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(areas,
                         [0.0, 0.2028, 0.7775, 0.9965])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1163, 0.2576])

    def test_area_never_above_fixed_eps_w(self):
        for b, c in ((3, 0), (7, 0), (6, 1), (20, 10),
                     (3, 1), (15, 1)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MB)
            self.assertLessEqual(new[A]["yolo"],
                                 new[W]["yolo"])
            self.assertGreaterEqual(new[G]["yolo"], 0.0)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MB)
            self.assertEqual(new[A]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MB)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"],
                0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MB)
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
                **dict(MB, maximum_bias_area_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in MB.items()
                        if k !=
                        "contamination_breakdown_certificate"},
                       maximum_bias_area_shadow=True))
        out = dispatch(
            "senses_credibility",
            {"maximum_bias_area_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"maximum_bias_area_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
