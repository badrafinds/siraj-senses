"""Unknown-pattern fault delta: verdicts in the
unknown band are observed, so joint faults there
price above the flat prior."""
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
from test_missingness_share import MS
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

UD = dict(MS, unknown_pattern_fault_delta=True)


def fault_padded(events, pad):
    """events plus `pad` pair-only joint-fault events:
    no bystanders, difficulty unknown, verdicts seen."""
    sessions, outcomes = with_bystanders(events)
    for i in range(pad):
        ts = NOW + 4.5 * DAY + 1800 + i * 60
        for src in ("bloc-ocr-yolo", "bloc-asr-yolo"):
            outcomes.append({"source": src,
                             "verified": False,
                             "weight": 1.0, "ts": ts})
    return sessions, outcomes


class UnknownPatternFaultDelta(unittest.TestCase):
    def test_off_by_default_missingness_unchanged(self):
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **MS)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0579)
        self.assertNotIn(
            "overlap_separation_unknown_rate", new)

    def test_joint_faults_price_above_prior(self):
        # 7 unknown joint faults: unknown_rate
        # 7x7/7/9 = 0.7778, priced_unknown that rate
        # not 0.1, s 0.5 -> priced 0.3968, shrunk
        # 0.3309, t capped 0.1, n_info 1.0084,
        # sep_eff 0.3352 (missingness-share alone:
        # priced 0.0579, shrunk/t 0.0673).
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **UD)
        self.assertTrue(
            report["unknown_pattern_fault_delta"])
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.7778)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.3968)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.3309)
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

    def test_clean_padding_keeps_floor_exactly(self):
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **UD)
        self.assertEqual(
            new["overlap_separation_unknown_rate"]
            ["yolo"], 0.0)
        self.assertEqual(
            new["overlap_separation_priced_pooled"]
            ["yolo"], 0.0915)
        self.assertEqual(
            new["overlap_separation_pooled_shrunk"]
            ["yolo"], 0.0934)

    def test_monotone_in_fault_pad(self):
        priced = []
        for pad in (1, 7, 63):
            sessions, outcomes = fault_padded(
                LOW_FAULT, pad)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **UD)
            priced.append(
                new["overlap_separation_priced_pooled"]
                ["yolo"])
        self.assertEqual(priced, [0.0556, 0.3968, 0.8769])

    def test_all_known_is_missingness_exactly(self):
        for events, priced, shrunk in (
                (LOW_FAULT, 0.0159, 0.0346),
                (BORDER, 0.05, 0.06),
                (HARD_FAULTS, 0.1125, 0.11),
                (SPREAD, 0.2, 0.18)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes,
                         NOW + 8 * DAY, **UD)
            self.assertEqual(
                new["overlap_separation_unknown_rate"]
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
                         NOW + 8 * DAY, **UD)
            self.assertEqual(
                new["overlap_separation_effective"]
                ["yolo"], 0.0)
            self.assertEqual(
                new["overlap_blend_weight"]["yolo"], 1.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **UD)
        self.assertEqual(
            new["overlap_separation_mass_threshold"],
            {p: 0.1 for p in
             new["overlap_separation_mass_threshold"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **UD)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(MS,
                       unknown_pattern_fault_delta="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(MS,
                       missingness_share_priced_prior=False,
                       unknown_pattern_fault_delta=True))
        out = dispatch(
            "senses_credibility",
            {"unknown_pattern_fault_delta": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"unknown_pattern_fault_delta": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
