"""Band-overlap blend: near-copy bands earn nothing over
pooled pricing."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_kish_deflated import KISH
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER, SPLIT

OVERLAP = dict(KISH, band_overlap_blend=True)
# Faults spread across bands, two borderline-clean events:
# pooled expects 1.6, kish 1.5857, o = 2 x (2 x 0.5)/8
# = 0.25, so the blend moves expected up toward pooled.
SPREAD = [(0, 0, 0)] * 3 + [(1, 1, 0)] \
    + [(0, 1, 4), (1, 0, 4)] + [(1, 1, 2)] * 2


class BandOverlapBlend(unittest.TestCase):
    def test_off_by_default_kish_unchanged(self):
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_expected"]["yolo"], 0.425)
        self.assertNotIn("overlap_banked", new)

    def test_crisp_bands_untouched(self):
        # o = 0: raw blend is kish exactly, however far
        # pooled sits from it (1.6 vs 1.3333, 0.9 vs 1.5).
        for events, expected, pooled in (
                (EASY_FAULTS, 1.3333, 1.6),
                (HARD_FAULTS, 1.5, 0.9)):
            sessions, outcomes = with_bystanders(events)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **OVERLAP)
            self.assertTrue(report["band_overlap_blend"])
            self.assertEqual(
                new["overlap_coefficient"]["yolo"], 0.0)
            self.assertEqual(
                new["overlap_pooled_expected"]["yolo"],
                pooled)
            self.assertEqual(new["overlap_expected"]["yolo"],
                             expected)
            self.assertEqual(
                new["overlap_raw_expected"]["yolo"], expected)
            self.assertEqual(new["overlap_banked"],
                             new["kish_banked"])

    def test_borderline_blend_floored_at_split(self):
        # BORDER: o = 0.5, raw = 0.5 x 0.425 + 0.5 x 0.4
        # = 0.4125, floored at split 0.425 -- never less
        # relief than split-dilution.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_coefficient"]["yolo"],
                         0.5)
        self.assertEqual(new["overlap_raw_expected"]["yolo"],
                         0.4125)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]["yolo"])
        self.assertEqual(new["overlap_rho"]["yolo"], 0.415)
        self.assertEqual(new["overlap_entropy"],
                         new["kish_entropy"])

    def test_all_borderline_earns_nothing_over_pooled(self):
        # o = 1: raw blend is the pooled expectation
        # exactly; here pooled = stratified = 0.6667.
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_coefficient"]["yolo"],
                         1.0)
        self.assertEqual(new["overlap_raw_expected"]["yolo"],
                         new["overlap_pooled_expected"]["yolo"])
        self.assertEqual(new["overlap_expected"]["yolo"],
                         0.6667)
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])

    def test_spread_faults_blend_moves_toward_pooled(self):
        # SPREAD: o = 0.25, raw = 0.75 x 1.5857 + 0.25 x
        # 1.6 = 1.5893, inside [split, stratified], so the
        # blend stands and rho eases vs kish.
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_coefficient"]["yolo"],
                         0.25)
        self.assertEqual(new["kish_expected"]["yolo"],
                         1.5857)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5893)
        self.assertEqual(new["overlap_raw_expected"]["yolo"],
                         1.5893)
        self.assertLessEqual(
            new["overlap_expected"]["yolo"],
            new["difficulty_stratified_expected"]["yolo"])
        self.assertEqual(new["overlap_rho"]["yolo"], 0.4047)
        self.assertEqual(new["kish_rho"]["yolo"], 0.4049)

    def test_unknown_and_no_faults_unchanged(self):
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OVERLAP)
        self.assertEqual(new["overlap_expected"],
                         {p: 2.0 for p in PARTNERS})
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KISH, band_overlap_blend="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SPLIT, band_overlap_blend=True))
        out = dispatch("senses_credibility",
                       {"band_overlap_blend": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"band_overlap_blend": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
