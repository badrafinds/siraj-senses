"""Separation-weighted overlap: identical crisp bands are
theatre, separated bands keep kish."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import OVERLAP, SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_kish_deflated import KISH
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

SEP = dict(OVERLAP, separation_weighted_overlap=True)


class SeparationWeightedOverlap(unittest.TestCase):
    def test_off_by_default_overlap_unchanged(self):
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5893)
        self.assertNotIn("overlap_separation", new)
        self.assertNotIn("overlap_blend_weight", new)

    def test_identical_crisp_bands_blend_to_pooled(self):
        # EASY_FAULTS: o=0 but band rates identical, sep=0,
        # w=1 -- raw is pooled 1.6 exactly; the stratified
        # cap still holds expected at 1.3333.
        sessions, outcomes = with_bystanders(EASY_FAULTS)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **SEP)
        self.assertTrue(
            report["separation_weighted_overlap"])
        self.assertEqual(
            new["overlap_coefficient"]["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation"]["yolo"], 0.0)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 1.6)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"],
            new["overlap_pooled_expected"]["yolo"])
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.3333)

    def test_separated_crisp_bands_keep_kish(self):
        # HARD_FAULTS: easy band clean, sep=1, o=0, w=0 --
        # kish 1.5 stands however far pooled 0.9 sits.
        sessions, outcomes = with_bystanders(HARD_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(
            new["overlap_separation"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.0)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 1.5)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])

    def test_partial_separation_blends_harder(self):
        # SPREAD: o=0.25, sep=0.603, w=1-0.75x0.603
        # =0.5478 > o, so expected moves further toward
        # pooled than overlap alone: 1.5893 -> 1.5935.
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(
            new["overlap_separation"]["yolo"], 0.603)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.5478)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5935)
        self.assertEqual(new["overlap_rho"]["yolo"], 0.4044)
        self.assertLess(new["overlap_rho"]["yolo"],
                        new["kish_rho"]["yolo"])

    def test_borderline_and_all_borderline_guards_hold(self):
        # BORDER: sep=0.4318, w=0.7841, raw 0.4054 still
        # floored at split 0.425. ALL_BORDER: o=1, w=1,
        # raw is pooled exactly whatever sep says.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(
            new["overlap_separation"]["yolo"], 0.4318)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.7841)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.4054)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]["yolo"])
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"],
            new["overlap_pooled_expected"]["yolo"])
        self.assertEqual(new["overlap_expected"]["yolo"],
                         0.6667)

    def test_unknown_difficulty_untouched(self):
        # No known-difficulty events: weight 0, kish exact.
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(new["overlap_blend_weight"],
                         {p: 0.0 for p in
                          new["overlap_blend_weight"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(OVERLAP,
                       separation_weighted_overlap="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KISH,
                       separation_weighted_overlap=True))
        out = dispatch("senses_credibility",
                       {"separation_weighted_overlap": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"separation_weighted_overlap": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
