"""Exact sign-evidence shadow: asymmetry is
scale-blind, so scale the solo term by w = 1 - exact
two-sided sign p over discordant pairs (McNemar)."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_discordant_asymmetry import DA, split_padded
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import padded
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

ES = dict(DA, exact_sign_evidence_shadow=True)


class ExactSignEvidenceShadow(unittest.TestCase):
    def test_off_by_default_asymmetry_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.4762)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.127)
        self.assertNotIn(
            "overlap_separation_sign_evidence", new)

    def test_one_discordant_pair_proves_nothing(self):
        # b=1,c=0: asymmetry 1 but p = 1, w = 0.
        sessions, outcomes = split_padded(LOW_FAULT, 1, 0)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **ES)
        self.assertTrue(report["exact_sign_evidence_shadow"])
        self.assertEqual(
            new["overlap_separation_discordant_asymmetry"]
            ["yolo"], 1.0)
        self.assertEqual(
            new["overlap_separation_sign_evidence"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0264)

    def test_pure_seven_keeps_most_weight(self):
        # b=7,c=0: p = 2/128, w = 0.9844, shadow
        # 7/9 x w = 0.7656, priced 0.1993 (asymmetry
        # alone priced 0.2024).
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            new["overlap_separation_sign_evidence"]
            ["yolo"], 0.9844)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.7656)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.1993)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.1773)

    def test_same_asymmetry_different_scale(self):
        # b=2,c=1 and b=20,c=10 share asymmetry 1/3;
        # only the larger split is evidence.
        sessions, outcomes = split_padded(LOW_FAULT, 2, 1)
        _, small = run(sessions, outcomes,
                       NOW + 8 * DAY, **ES)
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, big = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            small["overlap_separation_discordant_asymmetry"]
            ["yolo"],
            big["overlap_separation_discordant_asymmetry"]
            ["yolo"])
        self.assertEqual(
            small["overlap_separation_sign_evidence"]
            ["yolo"], 0.0)
        self.assertEqual(
            big["overlap_separation_sign_evidence"]
            ["yolo"], 0.9013)
        self.assertEqual(
            big["overlap_separation_solo_shadow"]
            ["yolo"], 0.1878)

    def test_mixed_and_alternating(self):
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            new["overlap_separation_sign_evidence"]
            ["yolo"], 0.875)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.4167)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.1121)
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            new["overlap_separation_sign_evidence"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.1141)

    def test_joint_and_clean_unchanged(self):
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            new["overlap_separation_sign_evidence"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        priced, weights = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(
                LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **ES)
            weights.append(
                new["overlap_separation_sign_evidence"]
                ["yolo"])
            priced.append(
                new["overlap_separation_priced_pooled"]
                ["yolo"])
        self.assertEqual(weights,
                         [0.0, 0.375, 0.9297, 0.9995])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1376, 0.2583])

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159),
                               (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **ES)
            self.assertEqual(
                new["overlap_separation_sign_evidence"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_separation_priced_pooled"]
                ["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **ES)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes,
                     NOW + 8 * DAY, **ES)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(DA,
                       exact_sign_evidence_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict({k: v for k, v in DA.items()
                        if k != "discordant_asymmetry_shadow"},
                       exact_sign_evidence_shadow=True))
        out = dispatch(
            "senses_credibility",
            {"exact_sign_evidence_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"exact_sign_evidence_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
