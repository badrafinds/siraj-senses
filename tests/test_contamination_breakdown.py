"""Contamination breakdown certificate: report eps*,
the smallest prior contamination pushing w to 0.5.
Pricing unchanged; off is epsilon-contamination."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_band_overlap import SPREAD
from test_difficulty_stratified import (EASY_FAULTS,
                                        HARD_FAULTS,
                                        with_bystanders)
from test_discordant_asymmetry import split_padded
from test_double_fault import bloc_with_faults
from test_expected_coincidence import FLAKY, bloc_with_exposure
from test_known_exposure_shrink import padded
from test_one_sided_shadow import solo_padded
from test_partner_diversity import DAY, NOW
from test_pooled_relative_mass import LOW_FAULT
from test_epsilon_contamination_sign import EC
from test_seeded_standing import run
from test_soft_band import BORDER
from test_split_dilution import ALL_BORDER
from test_unknown_pattern_delta import fault_padded

BD = dict(EC, contamination_breakdown_certificate=True)
E = "overlap_separation_contamination_breakdown"
W = "overlap_separation_epsilon_contamination_sign_evidence"
P = "overlap_separation_priced_pooled"


class ContaminationBreakdownCertificate(unittest.TestCase):
    def test_off_by_default_epsilon_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 3, 0)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **EC)
        self.assertEqual(new[W]["yolo"], 0.7763)
        self.assertEqual(new[P]["yolo"], 0.081)
        self.assertNotIn(E, new)

    def test_floor_and_already_below_half_zero(self):
        # m < 3 floor, and b=2,c=1 already w <= 0.5
        # uncontaminated: eps* 0, pricing exact.
        for b, c, priced in ((1, 0, 0.0264), (2, 0, 0.0401),
                             (2, 1, 0.0511)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            report, new = run(sessions, outcomes,
                              NOW + 8 * DAY, **BD)
            self.assertTrue(
                report["contamination_breakdown_certificate"])
            self.assertEqual(new[E]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)

    def test_certificate_values_pricing_unchanged(self):
        for b, c, eps, priced in ((3, 0, 0.3333, 0.081),
                                  (6, 1, 0.3957, 0.108),
                                  (3, 1, 0.0625, 0.0556)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
            self.assertEqual(new[E]["yolo"], eps)
            self.assertEqual(new[P]["yolo"], priced)

    def test_no_half_ceiling_and_large_m_fragility(self):
        # Prior contamination is not data replacement:
        # b=7,c=0 survives eps* 0.84 > 1/2.
        sessions, outcomes = solo_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[E]["yolo"], 0.84)
        self.assertEqual(new[P]["yolo"], 0.1982)
        # b=20,c=10 has ~the b=6,c=1 posterior yet
        # eps* 0.2481 vs 0.3957: large-m fragility
        # the fixed eps=0.1 price hides.
        sessions, outcomes = split_padded(LOW_FAULT, 20, 10)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[E]["yolo"], 0.2481)
        self.assertEqual(new[P]["yolo"], 0.1719)

    def test_alternating_joint_clean_unchanged(self):
        sessions, outcomes = split_padded(LOW_FAULT, 4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[E]["yolo"], 0.0)
        self.assertEqual(new[P]["yolo"], 0.1141)
        sessions, outcomes = fault_padded(LOW_FAULT, 7)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[P]["yolo"], 0.3968)
        sessions, outcomes = padded(LOW_FAULT, 63)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new[P]["yolo"], 0.0915)

    def test_monotone_in_b_holding_c(self):
        eps, priced = [], []
        for b in (1, 3, 7, 15):
            sessions, outcomes = split_padded(LOW_FAULT, b, 1)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
            eps.append(new[E]["yolo"])
            priced.append(new[P]["yolo"])
        self.assertEqual(eps, [0.0, 0.0625, 0.5221, 0.9877])
        self.assertEqual(priced,
                         [0.0401, 0.0556, 0.1336, 0.2582])

    def test_eps_star_above_fixed_eps_means_w_above_half(self):
        # eps* > 0.1 exactly when contamination w at
        # eps=0.1 still exceeds 0.5 (b=3,c=0 yes;
        # b=3,c=1 eps* 0.0625, w 0.4268 no).
        for b, c in ((3, 0), (7, 0), (20, 10), (3, 1)):
            sessions, outcomes = split_padded(LOW_FAULT, b, c)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
            self.assertEqual(new[E]["yolo"] > 0.1,
                             new[W]["yolo"] > 0.5)

    def test_all_known_identical_and_invalid(self):
        for events, priced in ((LOW_FAULT, 0.0159), (BORDER, 0.05),
                               (HARD_FAULTS, 0.1125),
                               (SPREAD, 0.2)):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
            self.assertEqual(new[E]["yolo"], 0.0)
            self.assertEqual(new[P]["yolo"], priced)
        for events in (EASY_FAULTS, ALL_BORDER):
            sessions, outcomes = with_bystanders(events)
            _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
            self.assertEqual(
                new["overlap_separation_effective"]["yolo"], 0.0)
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **BD)
        self.assertEqual(new["overlap_expected"],
                         new["kish_expected"])
        sessions, outcomes = bloc_with_faults(1)
        base = dict(whitewash_guard=True,
                    inheritance_forgiveness=True,
                    partner_diversity=True,
                    partner_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict(BD,
                       contamination_breakdown_certificate="yes"))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, **base,
                **dict({k: v for k, v in BD.items()
                        if k != "epsilon_contamination_sign_shadow"},
                       contamination_breakdown_certificate=True))
        out = dispatch(
            "senses_credibility",
            {"contamination_breakdown_certificate": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"contamination_breakdown_certificate": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
