"""Mid-p sign-evidence shadow: exact w charges the
full observed mass; Lancaster mid-p charges half,
m >= 3 floor so one pair still proves nothing."""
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
from test_exact_sign_evidence import ES
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import padded
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

MP = dict(ES, mid_p_sign_evidence_shadow=True)
W = "overlap_separation_mid_p_sign_evidence"
P = "overlap_separation_priced_pooled"


class MidPSignEvidenceShadow(unittest.TestCase):
    def test_off_by_default_exact_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ES)
        self.assertEqual(new["overlap_separation_solo_shadow"]["yolo"], 0.4167)
        self.assertEqual(new[P]["yolo"], 0.1121)
        self.assertNotIn(W, new)

    def test_floor_one_and_two_pairs_exact(self):
        # Unguarded mid-p gives b=1,c=0 w 0.5; floor keeps 0.
        for b, w, priced in ((1, 0.0, 0.0264), (2, 0.5, 0.0401)):
            sessions, outcomes = split_padded(LOW_FAULT, b, 0)
            report, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
            self.assertTrue(report["mid_p_sign_evidence_shadow"])
            self.assertEqual(new[W]["yolo"], w)
            self.assertEqual(new[P]["yolo"], priced)

    def test_small_counts_less_conservative(self):
        # b=3,c=0: exact w 0.75, mid-p w 0.875.
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new["overlap_separation_sign_evidence"]["yolo"], 0.75)
        self.assertEqual(new[W]["yolo"], 0.875)
        self.assertEqual(new["overlap_separation_solo_shadow"]["yolo"], 0.525)
        self.assertEqual(new[P]["yolo"], 0.0899)
        # b=2,c=1: exact w 0, mid-p w 0.375.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[W]["yolo"], 0.375)
        self.assertEqual(new[P]["yolo"], 0.0511)

    def test_pure_seven_and_mixed(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[W]["yolo"], 0.9922)
        self.assertEqual(new["overlap_separation_solo_shadow"]["yolo"], 0.7717)
        self.assertEqual(new[P]["yolo"], 0.2009)
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[W]["yolo"], 0.9297)
        self.assertEqual(new[P]["yolo"], 0.1186)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[W]["yolo"], 0.9292)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[W]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        weights, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
            weights.append(new[W]["yolo"]); priced.append(new[P]["yolo"])
        self.assertEqual(weights, [0.0, 0.625, 0.9609, 0.9997])
        self.assertEqual(priced, [0.0401, 0.0556, 0.1419, 0.2584])

    def test_mid_p_never_below_exact(self):
        for b, c in ((3, 0), (6, 1), (5, 3), (20, 10)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
            self.assertGreaterEqual(
                new[W]["yolo"],
                new["overlap_separation_sign_evidence"]["yolo"])

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159), (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125), (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
            self.assertEqual(new[W]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
            self.assertEqual(new["overlap_separation_effective"]["yolo"], 0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **MP)
        self.assertEqual(new["overlap_expected"], new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        base = dict(whitewash_guard=True, inheritance_forgiveness=True,
                    partner_diversity=True, partner_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(sessions, outcomes, **base,
                **dict(ES, mid_p_sign_evidence_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(sessions, outcomes, **base,
                **dict({k: v for k, v in ES.items()
                        if k != "exact_sign_evidence_shadow"},
                       mid_p_sign_evidence_shadow=True))
        out = dispatch("senses_credibility",
                       {"mid_p_sign_evidence_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"mid_p_sign_evidence_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
