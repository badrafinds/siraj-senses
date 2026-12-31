"""Known-only pooled rate: unknown-difficulty padding
cannot dilute the rate the shrink is priced from."""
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
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

KO = dict(KE, known_only_pooled_rate=True)


class KnownOnlyPooledRate(unittest.TestCase):
    def test_off_by_default_known_exposure_unchanged(self):
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KE)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0224)
        self.assertNotIn(
            "overlap_separation_pooled_known", new)

    def test_padding_invariance_exact(self):
        # 63 unknown clean events diluted pooled_rate
        # itself, so known-weighted shrunk still fell
        # 0.0346 -> 0.0224. Known-only pooled (0.0159)
        # excludes unknown from numerator and
        # denominator: shrunk/t/n_info/sep_eff/w are
        # the unpadded values exactly. Floor holds kish.
        sessions, outcomes = padded(LOW_FAULT, 63)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **KO)
        self.assertTrue(report["known_only_pooled_rate"])
        self.assertEqual(
            new["overlap_separation_pooled_known"]
            ["yolo"], 0.0159)
        self.assertEqual(
            new["overlap_separation_known_exposure"]
            ["yolo"], 7)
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
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_any_pad_size_same_shrunk(self):
        for pad in (0, 7, 63):
            sessions, outcomes = padded(LOW_FAULT, pad)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **KO)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], 0.0346)

    def test_all_known_is_known_exposure_exactly(self):
        for events, known_rate, shrunk in (
                (LOW_FAULT, 0.0159, 0.0346),
                (BORDER, 0.05, 0.06),
                (HARD_FAULTS, 0.1125, 0.11),
                (SPREAD, 0.2, 0.18)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **KO)
            self.assertEqual(
                new["overlap_separation_pooled_known"]
                ["yolo"], known_rate)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)

    def test_thick_known_keeps_relief(self):
        sessions, outcomes = with_bystanders(
            LOW_FAULT * 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KO)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0311)

    def test_identical_and_no_known_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **KO)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KO)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KO)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KE, known_only_pooled_rate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(KE, known_exposure_shrink_weight=False,
                       known_only_pooled_rate=True))
        out = dispatch(
            "senses_credibility",
            {"known_only_pooled_rate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"known_only_pooled_rate": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
