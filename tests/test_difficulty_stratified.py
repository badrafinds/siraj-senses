"""Difficulty-stratified baseline: pooled base rates mix
easy and hard events; stratify before forgiving."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS
from test_dissent_proven import bloc_with_dissent
from test_double_fault import bloc_with_faults
from test_expected_coincidence import (BASE, FLAKY,
                                       bloc_with_exposure)
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run

STRAT = dict(BASE, difficulty_stratified_baseline=True)


def with_bystanders(events):
    """Bloc x4 + 4 splits, plus shared verified events for
    the yolo witness pair beside 6 bystander sources:
    (ocr_ok, asr_ok, bystanders_refuted) per event. The
    bystanders set the leave-pair-out difficulty."""
    sessions, outcomes = bloc_with_dissent(4, 4)
    for i, (ocr_ok, asr_ok, refuted) in enumerate(events):
        ts = NOW + 4.5 * DAY + i * 3600
        outcomes.append({
            "source": "bloc-ocr-yolo",
            "verified": bool(ocr_ok), "weight": 1.0, "ts": ts})
        outcomes.append({
            "source": "bloc-asr-yolo",
            "verified": bool(asr_ok), "weight": 1.0, "ts": ts})
        for k in range(6):
            outcomes.append({
                "source": f"bystander-{k}",
                "verified": k >= refuted, "weight": 1.0,
                "ts": ts})
    return sessions, outcomes


# Double faults on easy events (no bystander refuted),
# single faults on hard ones (4/6 bystanders refuted).
# Pooled base rates (each witness refuted 4/8) expect 1.6
# coincidences; per band each expects 0.6667, total
# 1.3333 -- the hard-event refutations no longer forgive
# the easy-event double faults.
EASY_FAULTS = [(0, 0, 0), (0, 0, 0), (1, 1, 0), (1, 1, 0),
               (0, 1, 4), (0, 1, 4), (1, 0, 4), (1, 0, 4)]
# Every refutation on hard events, clean easy events.
# Pooled expects 0.9 (each refuted 3/8); the hard band
# alone expects 1.5 -- failing together where everyone
# fails is mostly arithmetic.
HARD_FAULTS = [(0, 0, 4), (0, 0, 4), (0, 1, 4), (1, 0, 4),
               (1, 1, 0), (1, 1, 0), (1, 1, 0), (1, 1, 0)]


class DifficultyStratifiedBaseline(unittest.TestCase):
    def test_off_by_default_baseline_unchanged(self):
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **BASE)
        self.assertEqual(
            new["expected_coincidence_rho"]["yolo"], 0.3509)
        self.assertNotIn("difficulty_stratified_banked", new)

    def test_no_faults_keeps_baseline_exactly(self):
        sessions, outcomes = bloc_with_faults(0)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **STRAT)
        self.assertTrue(
            report["difficulty_stratified_baseline"])
        self.assertEqual(
            new["difficulty_stratified_expected"],
            {p: 0.0 for p in PARTNERS})
        self.assertEqual(new["difficulty_stratified_weights"],
                         new["expected_coincidence_weights"])
        self.assertEqual(new["difficulty_stratified_banked"],
                         new["expected_coincidence_banked"])

    def test_flaky_pair_full_relief_within_bands(self):
        # Flaky pair: hard band 6 exposed, each refuted 4,
        # expected 16/6 x 6/8 = 2.0 = both double faults;
        # easy band expects 0. Excess 0, full dissent
        # relief rho 0.3333, pooled kept rho 0.3509.
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **STRAT)
        self.assertEqual(
            new["difficulty_stratified_expected"],
            {p: 2.0 for p in PARTNERS})
        self.assertEqual(
            new["difficulty_stratified_bands"]["yolo"],
            {"easy": 0.0, "hard": 2.0, "unknown": 0.0})
        self.assertEqual(new["difficulty_stratified_rho"],
                         {p: 0.3333 for p in PARTNERS})
        self.assertEqual(new["difficulty_stratified_weights"],
                         {p: 0.5556 for p in PARTNERS})

    def test_easy_faults_taxed_harder_than_pooled(self):
        # Excess 2 - 1.3333 = 0.6667 credits: rho 0.3636,
        # above pooled 0.3509, below clawback 0.4444.
        sessions, outcomes = with_bystanders(EASY_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **STRAT)
        self.assertEqual(
            new["expected_coincidence_expected"]["yolo"], 1.6)
        self.assertEqual(
            new["difficulty_stratified_expected"]["yolo"],
            1.3333)
        self.assertEqual(
            new["difficulty_stratified_bands"]["yolo"],
            {"easy": 0.6667, "hard": 0.6667, "unknown": 0.0})
        self.assertEqual(
            new["difficulty_stratified_rho"]["yolo"], 0.3636)
        self.assertGreater(
            new["difficulty_stratified_rho"]["yolo"],
            new["expected_coincidence_rho"]["yolo"])
        self.assertLess(
            new["difficulty_stratified_rho"]["yolo"],
            new["double_fault_rho"]["yolo"])

    def test_hard_faults_forgiven_against_pooled(self):
        # Excess 2 - 1.5 = 0.5 credits: rho 0.3556, below
        # pooled 0.3865 -- the clean easy events were
        # diluting the hard band's base rates.
        sessions, outcomes = with_bystanders(HARD_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **STRAT)
        self.assertEqual(
            new["expected_coincidence_expected"]["yolo"], 0.9)
        self.assertEqual(
            new["difficulty_stratified_expected"]["yolo"], 1.5)
        self.assertEqual(
            new["difficulty_stratified_bands"]["yolo"],
            {"easy": 0.0, "hard": 1.5, "unknown": 0.0})
        self.assertEqual(
            new["difficulty_stratified_rho"]["yolo"], 0.3556)
        self.assertLess(
            new["difficulty_stratified_rho"]["yolo"],
            new["expected_coincidence_rho"]["yolo"])

    def test_thin_band_falls_back_to_pooled(self):
        # Faults are the only shared events, all hard, easy
        # band empty: stratified equals pooled exactly
        # (expected 1.0, rho 0.381), never full relief on
        # faults alone.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **STRAT)
        self.assertEqual(
            new["difficulty_stratified_expected"],
            new["expected_coincidence_expected"])
        self.assertEqual(new["difficulty_stratified_rho"],
                         new["expected_coincidence_rho"])
        self.assertEqual(new["difficulty_stratified_banked"],
                         new["expected_coincidence_banked"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(BASE,
                       difficulty_stratified_baseline="yes"))
        out = dispatch(
            "senses_credibility",
            {"difficulty_stratified_baseline": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"difficulty_stratified_baseline": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
