"""One-sided unknown shadow: solo faulting in the
unknown band with a clean partner is discordant-pair
evidence and prices above the flat prior."""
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
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import UD, fault_padded

OS = dict(UD, one_sided_unknown_shadow=True)


def solo_padded(events, pad):
    """events plus `pad` pair-only solo-fault events:
    one source refuted, partner clean, no bystanders."""
    sessions, outcomes = with_bystanders(events)
    for i in range(pad):
        ts = NOW + 4.5 * DAY + 1800 + i * 60
        for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
            outcomes.append(
                {"source": src,
                 "verified": src != "bloc-ocr-yolo",
                 "weight": 1.0, "ts": ts})
    return sessions, outcomes


class OneSidedUnknownShadow(unittest.TestCase):
    def test_off_by_default_unknown_pattern_unchanged(self):
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **UD)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0579)
        self.assertNotIn(
            "overlap_separation_solo_shadow", new)

    def test_solo_faults_price_above_prior(self):
        # 7 unknown solo faults: solo_shadow
        # 7/9 x clean share 1 = 0.7778, half-weight
        # 0.3889 > prior, s 0.5 -> priced 0.2024,
        # shrunk 0.1796, t capped 0.1, n_info 1.0084,
        # sep_eff 0.3352 (unknown-pattern alone priced
        # 0.0579, shrunk/t 0.0673); joint equivalent
        # priced 0.3968, so solo costs less than joint.
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **OS)
        self.assertTrue(
            report["one_sided_unknown_shadow"])
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.7778)
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.2024)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.1796)
        self.assertEqual(
            new["overlap_separation_mass_threshold"]
            ["yolo"], 0.1)
        self.assertEqual(
            new["overlap_separation_n_info"]["yolo"],
            1.0084)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.3352)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["kish_expected"]["yolo"])

    def test_joint_faults_unchanged(self):
        # Joint faults zero the partner-clean share:
        # solo_shadow 0, unknown_rate prices alone,
        # exactly unknown-pattern's numbers.
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OS)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.7778)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.3968)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.3309)

    def test_clean_padding_keeps_floor_exactly(self):
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OS)
        self.assertEqual(
            new["overlap_separation_solo_shadow"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0915)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0934)

    def test_monotone_in_solo_pad(self):
        priced = []
        for pad in (1, 7, 63):
            sessions, outcomes = solo_padded(
                LOW_FAULT, pad)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **OS)
            priced.append(
                new["overlap_separation_priced_pooled"]
                ["yolo"])
        self.assertEqual(priced, [0.0347, 0.2024, 0.4385])

    def test_all_known_is_unknown_pattern_exactly(self):
        for events, priced, shrunk in (
                (LOW_FAULT, 0.0159, 0.0346),
                (BORDER, 0.05, 0.06),
                (HARD_FAULTS, 0.1125, 0.11),
                (SPREAD, 0.2, 0.18)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **OS)
            self.assertEqual(
                new["overlap_separation_solo_shadow"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_separation_priced_pooled"]
                ["yolo"], priced)
            self.assertEqual(
                new["overlap_separation_pooled_shrunk"]
                ["yolo"], shrunk)

    def test_identical_and_no_known_unchanged(self):
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **OS)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OS)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **OS)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(UD,
                       one_sided_unknown_shadow="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(UD,
                       unknown_pattern_fault_delta=False,
                       one_sided_unknown_shadow=True))
        out = dispatch(
            "senses_credibility",
            {"one_sided_unknown_shadow": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"one_sided_unknown_shadow": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
