"""Kish-deflated band shrink: a band built from halves is
weaker evidence than one built from wholes."""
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
from test_split_dilution import ALL_BORDER, SPLIT

KISH = dict(SPLIT, kish_deflated_band_shrink=True)


class KishDeflatedBandShrink(unittest.TestCase):
    def test_off_by_default_split_unchanged(self):
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SPLIT)
        self.assertEqual(
            new["split_dilution_expected"]["yolo"], 0.425)
        self.assertNotIn("kish_banked", new)

    def test_far_from_edge_is_split_exactly(self):
        # Crisp membership: share(1-share) = 0, so band
        # n_eff equals exposed (4 and 4) and kish is split
        # to the digit.
        for events, expected in ((EASY_FAULTS, 1.3333),
                                 (HARD_FAULTS, 1.5)):
            sessions, outcomes = with_bystanders(events)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **KISH)
            self.assertTrue(
                report["kish_deflated_band_shrink"])
            self.assertEqual(new["kish_expected"]["yolo"],
                             expected)
            self.assertEqual(
                new["kish_raw_expected"]["yolo"], expected)
            self.assertEqual(new["kish_banked"],
                             new["split_dilution_banked"])
            self.assertEqual(new["kish_entropy"],
                             new["split_dilution_entropy"])

    def test_borderline_band_deflated_and_thin(self):
        # BORDER: easy exposed 6 built partly from halves
        # -> n_eff 5, band 1/6 x 5/7 = 0.119 (soft 0.125);
        # hard exposed 2 from four halves -> n_eff 1 < 2,
        # thin, falls back to pooled 0.05 x 2 = 0.1 (soft
        # 0.25). Raw kish 0.219 + correction 0.05 = 0.269,
        # floored at split 0.425: never less relief than
        # split-dilution, banked and rho unchanged.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_band_n_eff"]["yolo"],
                         {"easy": 5.0, "hard": 1.0,
                          "unknown": 0.0})
        self.assertEqual(new["kish_bands"]["yolo"],
                         {"easy": 0.119, "hard": 0.1,
                          "unknown": 0.0})
        self.assertEqual(new["kish_raw_expected"]["yolo"],
                         0.269)
        self.assertEqual(new["kish_expected"]["yolo"],
                         new["split_dilution_expected"]["yolo"])
        self.assertEqual(new["kish_rho"]["yolo"], 0.415)
        self.assertEqual(new["kish_banked"],
                         new["split_dilution_banked"])

    def test_all_borderline_both_bands_thin(self):
        # Every event borderline: each band exposed 2 from
        # halves -> n_eff 1, both thin, pooled pricing
        # 0.1667 x 2 = 0.3333 per band, total exactly the
        # stratified/split 0.6667. No correction room left.
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_band_n_eff"]["yolo"],
                         {"easy": 1.0, "hard": 1.0,
                          "unknown": 0.0})
        self.assertEqual(new["kish_bands"]["yolo"],
                         {"easy": 0.3333, "hard": 0.3333,
                          "unknown": 0.0})
        self.assertEqual(new["kish_expected"]["yolo"],
                         0.6667)
        self.assertEqual(new["kish_banked"],
                         new["split_dilution_banked"])

    def test_eight_halves_weaker_than_four_wholes(self):
        # The n_eff arithmetic itself: eight half-events
        # in a band give exposed 4, co-membership 2, n_eff
        # 2; four whole events give exposed 4, n_eff 4.
        # ALL_BORDER doubled is eight borderline events.
        sessions, outcomes = with_bystanders(
            ALL_BORDER + ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_band_n_eff"]["yolo"]
                         ["easy"], 2.0)
        sessions, outcomes = with_bystanders(HARD_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_band_n_eff"]["yolo"]
                         ["hard"], 4.0)

    def test_unknown_and_no_faults_unchanged(self):
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_expected"],
                         new["split_dilution_expected"])
        self.assertEqual(new["kish_banked"],
                         new["split_dilution_banked"])
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KISH)
        self.assertEqual(new["kish_expected"],
                         {p: 2.0 for p in PARTNERS})
        self.assertEqual(new["kish_banked"],
                         new["split_dilution_banked"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SPLIT,
                       kish_deflated_band_shrink="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SOFT,
                       kish_deflated_band_shrink=True))
        out = dispatch("senses_credibility",
                       {"kish_deflated_band_shrink": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"kish_deflated_band_shrink": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
