"""Discordant asymmetry shadow: exact unknown 2x2
solo split b/c scaled by |b-c|/(b+c), so alternating
solo faults are not priced as one-sided evidence."""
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
from test_known_exposure_shrink import padded
from test_one_sided_shadow import OS, solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import UD, fault_padded

DA = dict(OS, discordant_asymmetry_shadow=True)


def split_padded(events, b, c):
    """events plus b solo faults by one source and c
    by its partner, pair-only (unknown band)."""
    sessions, outcomes = with_bystanders(events)
    i = 0
    for fault_src, n in (("bloc-ocr-yolo", b),
                         ("bloc-asr-yolo", c)):
        for _ in range(n):
            ts = NOW + 4.5 * DAY + 1800 + i * 60
            i += 1
            for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
                outcomes.append(
                    {"source": src,
                     "verified": src != fault_src,
                     "weight": 1.0, "ts": ts})
    return sessions, outcomes


class DiscordantAsymmetryShadow(unittest.TestCase):
    def test_off_by_default_one_sided_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OS)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.5714)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.1508)
        self.assertNotIn(
            "overlap_separation_discordant_asymmetry",
            new)

    def test_pure_one_sided_is_one_sided_exactly(self):
        # b=7, c=0: asymmetry 1, shadow 7/9, priced
        # 0.2024 -- one-sided fixture unchanged.
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **DA)
        self.assertTrue(
            report["discordant_asymmetry_shadow"])
        self.assertEqual(
            new["overlap_separation_discordant_asymmetry"]
            ["yolo"], 1.0)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.7778)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.2024)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.1796)
        self.assertEqual(
            new["overlap_separation_effective"]
            ["yolo"], 0.3352)

    def test_alternating_is_unknown_pattern_exactly(self):
        # b=c=4: asymmetry 0, solo term zero; priced
        # is unknown-pattern's (unknown_rate 0.2 from
        # marginals still prices), not one-sided's
        # shadow 0.2.
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        _, ud = run(sessions, outcomes, NOW + 8 * DAY,
                    **UD)
        self.assertEqual(
            new["overlap_separation_discordant_asymmetry"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.2)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.1141)
        self.assertEqual(
            new["overlap_separation_priced_pooled"],
            ud["overlap_separation_priced_pooled"])

    def test_mixed_split_scales_by_asymmetry(self):
        # b=6, c=1: asymmetry 5/7, shadow
        # 6/9 x 5/7 = 0.4762, half 0.2381 > unknown
        # rate 0.0952, priced 0.127 (one-sided
        # marginal shadow 0.5714 priced 0.1508).
        sessions, outcomes = split_padded(LOW_FAULT, 6, 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(
            new["overlap_separation_discordant_asymmetry"]
            ["yolo"], 0.7143)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.4762)
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.0952)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.127)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.121)

    def test_joint_and_clean_unchanged(self):
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(
            new["overlap_separation_discordant_asymmetry"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        priced = []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(
                LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **DA)
            priced.append(
                new["overlap_separation_priced_pooled"]
                ["yolo"])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1474, 0.2585])

    def test_all_known_is_one_sided_exactly(self):
        for events, priced, shrunk in (
                (LOW_FAULT, 0.0159, 0.0346),
                (BORDER, 0.05, 0.06),
                (HARD_FAULTS, 0.1125, 0.11),
                (SPREAD, 0.2, 0.18)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **DA)
            self.assertEqual(
                new["overlap_separation_discordant_asymmetry"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_separation_priced_pooled"]
                ["yolo"], priced)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)

    def test_identical_no_known_and_invalid(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **DA)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(new["overlap_blend_weight"]
                             ["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **DA)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(OS,
                       discordant_asymmetry_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(UD,
                       discordant_asymmetry_shadow=True))
        out = dispatch(
            "senses_credibility",
            {"discordant_asymmetry_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"discordant_asymmetry_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
