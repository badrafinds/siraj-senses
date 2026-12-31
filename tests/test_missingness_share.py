"""Missingness-share priced prior: the unknown pattern
is priced at the prior, not excluded free."""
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
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import KE, padded
from test_known_only_pooled import KO
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

MS = dict(KO, missingness_share_priced_prior=True)


class MissingnessSharePricedPrior(unittest.TestCase):
    def test_off_by_default_known_only_unchanged(self):
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KO)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0346)
        self.assertNotIn(
            "overlap_separation_unknown_share", new)

    def test_padding_now_costs_relief(self):
        # Complete-case pooled_known excluded the 63
        # unknown events free: shrunk stayed 0.0346.
        # Pattern-mixture pricing weights the unknown
        # pattern at the 0.1 prior by its share
        # (s 0.8986): priced 0.0915, shrunk/t 0.0934,
        # n_info 1.058, sep_eff 0.346, w 0.654.
        # pooled_known itself is untouched.
        sessions, outcomes = padded(LOW_FAULT, 63)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **MS)
        self.assertTrue(
            report["missingness_share_priced_prior"])
        self.assertEqual(
            new["overlap_separation_unknown_share"]
            ["yolo"], 0.8986)
        self.assertEqual(
            new["overlap_separation_pooled_known"]
            ["yolo"], 0.0159)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0915)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0934)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0934)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            1.058)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.346)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.654)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_monotone_in_pad_size(self):
        shrunk = []
        for pad in (0, 7, 63, 630):
            sessions, outcomes = padded(LOW_FAULT, pad)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MS)
            shrunk.append(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"])
        self.assertEqual(
            shrunk, [0.0346, 0.0673, 0.0934, 0.0993])

    def test_all_known_is_known_only_exactly(self):
        for events, known_rate, shrunk in (
                (LOW_FAULT, 0.0159, 0.0346),
                (BORDER, 0.05, 0.06),
                (HARD_FAULTS, 0.1125, 0.11),
                (SPREAD, 0.2, 0.18)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MS)
            self.assertEqual(
                new["overlap_separation_unknown_share"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_separation_priced_pooled"]
                ["yolo"], known_rate)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)

    def test_thick_known_keeps_relief(self):
        sessions, outcomes = with_bystanders(
            LOW_FAULT * 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **MS)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0311)

    def test_identical_and_no_known_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **MS)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **MS)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **MS)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KO,
                       missingness_share_priced_prior="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KO, known_only_pooled_rate=False,
                       missingness_share_priced_prior=True))
        out = dispatch(
            "senses_credibility",
            {"missingness_share_priced_prior": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"missingness_share_priced_prior": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
