"""Split-dilution correction: soft expected must not dip
below both crisp endpoints it interpolates between."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS, STRAT,
                                        with_bystanders)
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_soft_band import BORDER, SOFT

SPLIT = dict(SOFT, split_dilution_correction=True)
# Every shared event borderline (d = 1/3): no clean easy
# events beside the faults.
ALL_BORDER = [(0, 0, 2), (0, 0, 2), (1, 1, 2), (1, 1, 2)]


class SplitDilutionCorrection(unittest.TestCase):
    def test_off_by_default_soft_unchanged(self):
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SOFT)
        self.assertEqual(new["soft_band_expected"]["yolo"],
                         0.375)
        self.assertNotIn("split_dilution_banked", new)

    def test_far_from_edge_is_soft_exactly(self):
        # w is 0 or 1 far from the edge, so w(1-w) = 0:
        # correction 0, corrected = soft = stratified.
        for events, expected in ((EASY_FAULTS, 1.3333),
                                 (HARD_FAULTS, 1.5)):
            sessions, outcomes = with_bystanders(events)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **SPLIT)
            self.assertTrue(
                report["split_dilution_correction"])
            self.assertEqual(
                new["split_dilution_expected"]["yolo"],
                expected)
            self.assertEqual(
                new["split_dilution_correction"]["yolo"], 0.0)
            self.assertEqual(new["split_dilution_banked"],
                             new["soft_band_banked"])
            self.assertEqual(new["split_dilution_entropy"],
                             new["soft_band_entropy"])

    def test_borderline_back_between_endpoints(self):
        # Soft dips to 0.375, below easy 0.4 and hard
        # 0.6667: splitting dilutes both bands. The
        # co-membership term adds 4 x 0.25 x 0.05 = 0.05
        # (four borderline events, pooled rate 0.05), so
        # corrected expected 0.425 sits between the crisp
        # endpoints, rho 0.415 between soft 0.4183 and
        # stratified 0.4, banked between soft and
        # stratified -- never more relief than stratified.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SPLIT)
        self.assertEqual(
            new["split_dilution_correction"]["yolo"], 0.05)
        self.assertEqual(
            new["split_dilution_expected"]["yolo"], 0.425)
        self.assertEqual(new["split_dilution_rho"]["yolo"],
                         0.415)
        self.assertGreater(new["split_dilution_banked"],
                           new["soft_band_banked"])
        self.assertLess(new["split_dilution_banked"],
                        new["difficulty_stratified_banked"])

    def test_edge_crossing_is_monotone(self):
        # k bystanders refuted on the fault events: soft
        # dips 0.4 -> 0.375 -> 0.6667 across the edge;
        # corrected rises 0.4 -> 0.425 -> 0.6667, no dip,
        # no cliff.
        corrected = {}
        for k in (1, 2, 3):
            events = [(0, 0, k), (0, 0, k), (1, 1, k),
                      (1, 1, k)] + [(1, 1, 0)] * 4
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **SPLIT)
            corrected[k] = new[
                "split_dilution_expected"]["yolo"]
        self.assertEqual((corrected[1], corrected[2],
                          corrected[3]), (0.4, 0.425, 0.6667))

    def test_correction_capped_at_stratified(self):
        # All events borderline: soft 0.5, raw correction
        # 4 x 0.25 x 1/6 = 0.1667 lands corrected exactly
        # on stratified 0.6667 and no further; banked
        # equals stratified, rho back to the crisp 0.4.
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SPLIT)
        self.assertEqual(new["soft_band_expected"]["yolo"],
                         0.5)
        self.assertEqual(
            new["split_dilution_correction"]["yolo"], 0.1667)
        self.assertEqual(
            new["split_dilution_expected"]["yolo"],
            new["difficulty_stratified_expected"]["yolo"])
        self.assertEqual(new["split_dilution_rho"]["yolo"],
                         0.4)
        self.assertEqual(new["split_dilution_banked"],
                         new["difficulty_stratified_banked"])

    def test_unknown_and_no_faults_unchanged(self):
        # Unknown difficulty contributes no w(1-w); with
        # no faults there is nothing to correct. Both keep
        # soft exactly, correction 0.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SPLIT)
        self.assertEqual(new["split_dilution_expected"],
                         new["soft_band_expected"])
        self.assertEqual(new["split_dilution_correction"],
                         {p: 0.0 for p in PARTNERS})
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SPLIT)
        self.assertEqual(new["split_dilution_expected"],
                         {p: 2.0 for p in PARTNERS})
        self.assertEqual(new["split_dilution_banked"],
                         new["soft_band_banked"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SOFT,
                       split_dilution_correction="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(STRAT,
                       split_dilution_correction=True))
        out = dispatch("senses_credibility",
                       {"split_dilution_correction": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"split_dilution_correction": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
