"""Known-exposure shrink weight: unknown-difficulty
padding cannot buy low-fault relief."""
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
KE = dict(SP, known_exposure_shrink_weight=True)


def padded(events, pad):
    """events plus `pad` pair-only clean verified events:
    no bystanders, so difficulty unknown -- exposed
    grows, known exposure (ov_n) does not."""
    sessions, outcomes = with_bystanders(events)
    for i in range(pad):
        ts = NOW + 4.5 * DAY + 1800 + i * 60
        for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
            outcomes.append({
                "source": src, "verified": True,
                "weight": 1.0, "ts": ts})
    return sessions, outcomes


class KnownExposureShrinkWeight(unittest.TestCase):
    def test_off_by_default_shrunk_unchanged(self):
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SP)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.003)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.02)
        self.assertNotIn(
            "overlap_separation_known_exposure", new)

    def test_unknown_padding_cannot_buy_relief(self):
        # 63 unknown clean events: exposed 7 -> 70, so
        # exposure-weighted shrink collapses to the
        # 0.02 floor (n_info 2.3166, sep_eff 0.5367).
        # Known-weighted (ov_n 7) shrunk stays 0.0224,
        # t 0.0224, n_info 2.2305, sep_eff 0.5272 --
        # padding buys only what pooled_rate itself
        # moved, not shrink weight. Floor holds kish.
        sessions, outcomes = padded(LOW_FAULT, 63)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **KE)
        self.assertTrue(
            report["known_exposure_shrink_weight"])
        self.assertEqual(
            new["overlap_separation_known_exposure"]
            ["yolo"], 7)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0224)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0224)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            2.2305)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.5272)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.4728)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_padding_relief_is_graded_not_binary(self):
        # 7 unknown events: shrunk 0.0257 (between the
        # unpadded 0.0346 and the 63-pad 0.0224),
        # n_info 2.1208, sep_eff 0.5147.
        sessions, outcomes = padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KE)
        self.assertEqual(
            new["overlap_separation_known_exposure"]
            ["yolo"], 7)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0257)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            2.1208)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.5147)

    def test_all_known_is_shrunk_exactly(self):
        # No unknown events: ov_n == exposed, so every
        # all-known fixture matches shrunk-pooled.
        for events, shrunk, known in (
                (LOW_FAULT, 0.0346, 7),
                (BORDER, 0.06, 8),
                (HARD_FAULTS, 0.11, 8),
                (SPREAD, 0.18, 8)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **KE)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)
            self.assertEqual(
                new["overlap_separation_known_exposure"]
                ["yolo"], known)

    def test_thick_known_keeps_relief(self):
        sessions, outcomes = with_bystanders(
            LOW_FAULT * 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KE)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.0311)

    def test_identical_and_no_known_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **KE)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KE)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **KE)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SP,
                       known_exposure_shrink_weight="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(PR,
                       known_exposure_shrink_weight=True))
        out = dispatch(
            "senses_credibility",
            {"known_exposure_shrink_weight": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"known_exposure_shrink_weight": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
