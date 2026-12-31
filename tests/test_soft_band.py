"""Soft band membership: the 1/3 difficulty cliff becomes
fuzzy membership, repricing continuously."""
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

SOFT = dict(STRAT, soft_band_membership=True)
# Double faults at d = 2/6 = 1/3 exactly (the old cliff
# edge), clean easy events beside them.
BORDER = [(0, 0, 2), (0, 0, 2), (1, 1, 2), (1, 1, 2)] \
    + [(1, 1, 0)] * 4


class SoftBandMembership(unittest.TestCase):
    def test_off_by_default_stratified_unchanged(self):
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **STRAT)
        self.assertEqual(
            new["difficulty_stratified_expected"]["yolo"],
            0.6667)
        self.assertNotIn("soft_band_banked", new)

    def test_far_from_edge_is_stratified_exactly(self):
        # d = 0 (easy membership 1) and d = 4/6 (0): soft
        # equals stratified to the digit, entropy 0.
        for events, expected, rho in (
                (EASY_FAULTS, 1.3333, 0.3636),
                (HARD_FAULTS, 1.5, 0.3556)):
            sessions, outcomes = with_bystanders(events)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **SOFT)
            self.assertTrue(report["soft_band_membership"])
            self.assertEqual(
                new["soft_band_expected"]["yolo"], expected)
            self.assertEqual(new["soft_band_rho"]["yolo"], rho)
            self.assertEqual(
                new["soft_band_bands"]["yolo"],
                new["difficulty_stratified_bands"]["yolo"])
            self.assertEqual(
                new["soft_band_entropy"]["yolo"], 0.0)
            self.assertEqual(new["soft_band_banked"],
                             new["difficulty_stratified_banked"])

    def test_borderline_splits_fractionally(self):
        # At d = 1/3 membership is 50/50: easy band gets
        # fractional exposed 6, refuted 1 each -> 0.125;
        # hard exposed 2, refuted 1 each -> 0.25; total
        # 0.375 vs crisp-hard 0.6667. Splitting dilutes
        # both bands' base rates, so borderline faults
        # are taxed slightly harder (rho 0.4183 > 0.4),
        # never forgiven by a label flip. Entropy: half
        # the events maximally borderline -> mean 0.5.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SOFT)
        self.assertEqual(new["soft_band_bands"]["yolo"],
                         {"easy": 0.125, "hard": 0.25,
                          "unknown": 0.0})
        self.assertEqual(
            new["soft_band_expected"]["yolo"], 0.375)
        self.assertEqual(new["soft_band_rho"]["yolo"], 0.4183)
        self.assertEqual(
            new["soft_band_entropy"]["yolo"], 0.5)
        self.assertLess(new["soft_band_banked"],
                        new["difficulty_stratified_banked"])

    def test_one_bystander_flip_no_longer_cliffs(self):
        # k bystanders refuted on the fault events: crisp
        # jumps 0.4 -> 0.6667 between k=1 (d=1/6, easy)
        # and k=2 (d=1/3, hard) then flat; soft endpoints
        # equal crisp at k=1 and k=3 (membership 1 and 0)
        # and the borderline value sits near the easy
        # end, not past the hard jump.
        soft, crisp = {}, {}
        for k in (1, 2, 3):
            events = [(0, 0, k), (0, 0, k), (1, 1, k),
                      (1, 1, k)] + [(1, 1, 0)] * 4
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **SOFT)
            soft[k] = new["soft_band_expected"]["yolo"]
            crisp[k] = new[
                "difficulty_stratified_expected"]["yolo"]
        self.assertEqual((crisp[1], crisp[2], crisp[3]),
                         (0.4, 0.6667, 0.6667))
        self.assertEqual((soft[1], soft[2], soft[3]),
                         (0.4, 0.375, 0.6667))
        self.assertLess(abs(soft[2] - soft[1]),
                        abs(crisp[2] - crisp[1]))

    def test_unknown_difficulty_unchanged(self):
        # Faults only, no bystanders: unknown band at the
        # pooled rate, soft equals stratified exactly.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SOFT)
        self.assertEqual(new["soft_band_expected"],
                         new["difficulty_stratified_expected"])
        self.assertEqual(new["soft_band_rho"],
                         new["difficulty_stratified_rho"])
        self.assertEqual(new["soft_band_entropy"],
                         {p: 0.0 for p in PARTNERS})

    def test_no_faults_keeps_stratified_exactly(self):
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SOFT)
        self.assertEqual(new["soft_band_expected"],
                         {p: 2.0 for p in PARTNERS})
        self.assertEqual(new["soft_band_weights"],
                         new["difficulty_stratified_weights"])
        self.assertEqual(new["soft_band_banked"],
                         new["difficulty_stratified_banked"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(STRAT, soft_band_membership="yes"))
        out = dispatch("senses_credibility",
                       {"soft_band_membership": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"soft_band_membership": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
