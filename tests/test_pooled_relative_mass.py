"""Pooled-relative mass threshold: a low-fault journal
is not priced weak forever by an absolute 0.1."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_double_fault import bloc_with_faults
from test_evidence_separation import EV
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

RV = dict(EV, rate_variance_priced_separation=True)
PR = dict(RV, pooled_relative_mass_threshold=True)
# One joint hard fault, everything else clean: pooled
# rate 0.1111/7 = 0.0159, band mass 0.0417, sep 1.
LOW_FAULT = [(0, 0, 4)] + [(1, 1, 0)] * 3 + [(1, 1, 4)] * 3


class PooledRelativeMassThreshold(unittest.TestCase):
    def test_off_by_default_rate_variance_unchanged(self):
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **RV)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            0.6854)
        self.assertNotIn(
            "overlap_separation_mass_threshold", new)

    def test_low_fault_journal_earns_relief_at_floor(self):
        # t = min(0.1, max(0.02, 0.0159)) = 0.02 floor:
        # factor 0.0417/0.0617 = 0.6757 vs absolute
        # 0.2941, n_info 1.0084 -> 2.3166, sep_eff
        # 0.3352 -> 0.5367, w 0.6648 -> 0.4633, raw
        # 0.1297 -> 0.1409 toward kish; floor holds.
        sessions, outcomes = with_bystanders(LOW_FAULT)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **PR)
        self.assertTrue(
            report["pooled_relative_mass_threshold"])
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.02)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            2.3166)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.5367)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.4633)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.1409)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_mid_pooled_rate_adapts_partway(self):
        # BORDER pooled 0.4/8 = 0.05 -> t 0.05: n_info
        # 0.6854 -> 0.9713, sep_eff 0.1102 -> 0.1412,
        # w 0.9449 -> 0.9294, raw 0.4014 -> 0.4018
        # floored at split 0.425.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **PR)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.05)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            0.9713)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.1412)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.9294)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.4018)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]
                         ["yolo"])

    def test_normal_journals_capped_at_absolute(self):
        # Pooled rate >= 0.1: t stays 0.1 exactly, so
        # HARD_FAULTS/SPREAD are rate-variance exact --
        # relative never prices stricter than absolute.
        for events, n_info, expected in (
                (HARD_FAULTS, 3.1579, 1.5),
                (SPREAD, 2.4321, 1.5965)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **PR)
            self.assertEqual(
                new["overlap_separation_mass_threshold"]
                ["yolo"], 0.1)
            self.assertEqual(
                new["overlap_separation_n_info"]["yolo"],
                n_info)
            self.assertEqual(
                new["overlap_expected"]["yolo"], expected)

    def test_identical_and_all_borderline_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **PR)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)

    def test_no_known_difficulty_untouched(self):
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **PR)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **PR)
        self.assertEqual(
            new["overlap_separation_n_info"],
            {p: 0.0
             for p in new["overlap_separation_n_info"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(RV,
                       pooled_relative_mass_threshold="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(EV,
                       pooled_relative_mass_threshold=True))
        out = dispatch("senses_credibility",
                       {"pooled_relative_mass_threshold":
                        "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"pooled_relative_mass_threshold":
                        True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
