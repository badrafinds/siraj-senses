"""Shrunk-pooled threshold: thin lucky-quiet journals
earn low-fault relief gradually, not at face value."""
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
from test_pooled_relative_mass import LOW_FAULT, PR
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

SP = dict(PR, shrunk_pooled_threshold=True)


class ShrunkPooledThreshold(unittest.TestCase):
    def test_off_by_default_pooled_relative_unchanged(self):
        sessions, outcomes = with_bystanders(LOW_FAULT)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **PR)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.02)
        self.assertNotIn(
            "overlap_separation_pooled_shrunk", new)

    def test_thin_low_fault_earns_relief_gradually(self):
        # Pooled 0.0159 over 7 exposed shrinks toward
        # the 0.1 prior (k=2): (7x0.0159+0.2)/9 =
        # 0.0346, so t 0.02 -> 0.0346, n_info 2.3166
        # -> 1.8739, sep_eff 0.5367 -> 0.4837 -- still
        # well above absolute (1.0084/0.3352), floor
        # holds kish.
        sessions, outcomes = with_bystanders(LOW_FAULT)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **SP)
        self.assertTrue(report["shrunk_pooled_threshold"])
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0346)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0346)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            1.8739)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.4837)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.5163)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.138)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_borderline_shrinks_partway_to_prior(self):
        # BORDER pooled 0.05 over 8 exposed:
        # (8x0.05+0.2)/10 = 0.06 -> t 0.05 -> 0.06,
        # n_info 0.9713 -> 0.8965, sep_eff 0.1412 ->
        # 0.1337, raw floored at split.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SP)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.06)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.06)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            0.8965)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.1337)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]
                         ["yolo"])

    def test_thick_low_fault_keeps_most_relief(self):
        # Same low-fault pattern x10: exposure grows,
        # shrunk t falls toward pooled (0.0346 ->
        # 0.0311) instead of staying at the prior.
        sessions, outcomes = with_bystanders(
            LOW_FAULT * 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SP)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0311)
        self.assertLess(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0346)

    def test_normal_journals_capped_unchanged(self):
        # Shrunk pooled still >= 0.1 (hard 0.11, spread
        # 0.18): t caps at 0.1, pooled-relative exact.
        for events, shrunk, n_info, expected in (
                (HARD_FAULTS, 0.11, 3.1579, 1.5),
                (SPREAD, 0.18, 2.4321, 1.5965)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **SP)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)
            self.assertEqual(
                new["overlap_separation_mass_threshold"]
                ["yolo"], 0.1)
            self.assertEqual(
                new["overlap_separation_n_info"]["yolo"],
                n_info)
            self.assertEqual(
                new["overlap_expected"]["yolo"], expected)

    def test_identical_and_no_known_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **SP)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SP)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SP)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(PR, shrunk_pooled_threshold="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(EV, shrunk_pooled_threshold=True))
        out = dispatch("senses_credibility",
                       {"shrunk_pooled_threshold": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"shrunk_pooled_threshold": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
