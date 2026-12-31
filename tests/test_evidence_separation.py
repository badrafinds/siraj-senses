"""Evidence-weighted separation: thin bands cannot fake
full separation on luck."""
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
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run
from test_separation_overlap import SEP
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER

EV = dict(SEP, evidence_weighted_separation=True)


class EvidenceWeightedSeparation(unittest.TestCase):
    def test_off_by_default_separation_unchanged(self):
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **SEP)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5935)
        self.assertNotIn("overlap_separation_effective", new)
        self.assertNotIn("overlap_separation_n_h", new)

    def test_thick_separated_bands_shrink_partway(self):
        # HARD_FAULTS: sep 1 but band n_eff 4/4, n_h 4,
        # sep_eff 4/6=0.6667, w 0.3333 -- raw blends
        # partway to pooled 0.9 (1.3); split floor still
        # holds expected at 1.5.
        sessions, outcomes = with_bystanders(HARD_FAULTS)
        report, new = run(sessions, outcomes,
                          NOW + 8 * DAY, **EV)
        self.assertTrue(
            report["evidence_weighted_separation"])
        self.assertEqual(
            new["overlap_separation"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_separation_n_h"]["yolo"], 4.0)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.6667)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.3333)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 1.3)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.5)

    def test_thinner_band_dominates_harmonic_mean(self):
        # BORDER: band n_eff 5/1, harmonic n_h 1.6667
        # (arithmetic would say 3) -- the thin hard band
        # prices the evidence. sep 0.4318 -> eff 0.1963,
        # w 0.9019, raw 0.4025 floored at split 0.425.
        sessions, outcomes = with_bystanders(BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["kish_band_n_eff"]["yolo"],
            {"easy": 5.0, "hard": 1.0, "unknown": 0.0})
        self.assertEqual(
            new["overlap_separation_n_h"]["yolo"], 1.6667)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.1963)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.9019)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 0.4025)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         new["split_dilution_expected"]["yolo"])

    def test_spread_blends_harder_than_separation_alone(self):
        # SPREAD: n_eff 4.5/2.5, n_h 3.2143, sep 0.603
        # -> eff 0.3717, w 0.7212 > 0.5478, expected
        # 1.5935 -> 1.596 toward pooled 1.6, rho falls.
        sessions, outcomes = with_bystanders(SPREAD)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["overlap_separation_n_h"]["yolo"], 3.2143)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"],
            0.3717)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 0.7212)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         1.596)
        self.assertEqual(new["overlap_rho"]["yolo"], 0.4043)
        self.assertLess(new["overlap_rho"]["yolo"], 0.4044)

    def test_identical_and_all_borderline_unchanged(self):
        # sep 0 stays 0 however thick; o=1 stays pooled.
        sessions, outcomes = with_bystanders(EASY_FAULTS)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["overlap_separation_effective"]["yolo"], 0.0)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_raw_expected"]["yolo"], 1.6)
        sessions, outcomes = with_bystanders(ALL_BORDER)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["overlap_separation_n_h"]["yolo"], 1.0)
        self.assertEqual(
            new["overlap_blend_weight"]["yolo"], 1.0)
        self.assertEqual(new["overlap_expected"]["yolo"],
                         0.6667)

    def test_no_known_difficulty_untouched(self):
        # FLAKY bands are crisp+separated (sep 1, o 0) but
        # thin (n_h 3): sep_eff 0.6, w 0.4 -- raw blends,
        # split floor still holds expected/banked at kish.
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["overlap_separation_effective"],
            {p: 0.6 for p in
             new["overlap_separation_effective"]})
        self.assertEqual(
            new["overlap_separation_n_h"],
            {p: 3.0 for p in new["overlap_separation_n_h"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        self.assertEqual(new["overlap_banked"],
                         new["kish_banked"])
        # No known-difficulty events: n_h 0, sep_eff 0,
        # kish exact.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **EV)
        self.assertEqual(
            new["overlap_separation_n_h"],
            {p: 0.0 for p in new["overlap_separation_n_h"]})
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SEP,
                       evidence_weighted_separation="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(SEP, separation_weighted_overlap=False,
                       evidence_weighted_separation=True))
        out = dispatch("senses_credibility",
                       {"evidence_weighted_separation": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"evidence_weighted_separation": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
