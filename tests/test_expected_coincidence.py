"""Expected-coincidence baseline: only excess shared
failure proves correlation."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS
from test_dissent_proven import ON, bloc_with_dissent
from test_double_fault import CLAW, bloc_with_faults
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run

BASE = dict(CLAW, expected_coincidence_baseline=True)


def bloc_with_exposure(patterns):
    """Bloc x4 + 4 splits, plus shared verified events:
    (ocr_verified, asr_verified) per event, before the
    partners corroborate the candidate."""
    sessions, outcomes = bloc_with_dissent(4, 4)
    for partner in PARTNERS:
        for i, (ocr_ok, asr_ok) in enumerate(patterns):
            ts = NOW + 4.5 * DAY + i * 3600
            outcomes.append({
                "source": f"bloc-ocr-{partner}",
                "verified": bool(ocr_ok), "weight": 1.0,
                "ts": ts})
            outcomes.append({
                "source": f"bloc-asr-{partner}",
                "verified": bool(asr_ok), "weight": 1.0,
                "ts": ts})
    return sessions, outcomes


# 8 shared events, 2 double faults either way. Flaky: each
# witness refuted in 4 of 8, so expected coincidence is
# 4*4/8 = 2, shrunk x8/10 = 1.6. Reliable: each refuted
# only in the 2 shared faults, expected 2*2/8 x 0.8 = 0.4.
FLAKY = [(0, 0), (0, 0), (0, 1), (0, 1),
         (1, 0), (1, 0), (1, 1), (1, 1)]
RELIABLE = [(0, 0), (0, 0)] + [(1, 1)] * 6


class ExpectedCoincidenceBaseline(unittest.TestCase):
    def test_off_by_default_clawback_unchanged(self):
        sessions, outcomes = bloc_with_faults(4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **CLAW)
        self.assertEqual(new["double_fault_weights"]["yolo"],
                         0.5238)
        self.assertNotIn("expected_coincidence_banked", new)

    def test_no_faults_keeps_clawback_exactly(self):
        sessions, outcomes = bloc_with_faults(0)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **BASE)
        self.assertTrue(
            report["expected_coincidence_baseline"])
        self.assertEqual(
            new["expected_coincidence_expected"],
            {p: 0.0 for p in PARTNERS})
        self.assertEqual(new["expected_coincidence_weights"],
                         new["double_fault_weights"])
        self.assertEqual(new["expected_coincidence_banked"],
                         new["double_fault_banked"])

    def test_flaky_pair_not_taxed_for_arithmetic(self):
        # Excess = 2 - 1.6 = 0.4 credits: dissent_eff 3.6,
        # rho 0.6667 x 4/7.6 = 0.3509, near full relief
        # 0.3333 and well under clawback rho 0.4444.
        sessions, outcomes = bloc_with_exposure(FLAKY)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **BASE)
        self.assertEqual(
            new["expected_coincidence_expected"],
            {p: 1.6 for p in PARTNERS})
        self.assertEqual(new["expected_coincidence_rho"],
                         {p: 0.3509 for p in PARTNERS})
        self.assertEqual(new["expected_coincidence_weights"],
                         {p: 0.5536 for p in PARTNERS})
        self.assertLess(new["expected_coincidence_rho"]["yolo"],
                        new["double_fault_rho"]["yolo"])

    def test_reliable_pair_taxed_nearly_in_full(self):
        # Same 2 double faults, low base rates: excess =
        # 2 - 0.4 = 1.6, rho 0.6667 x 4/6.4 = 0.4167 --
        # taxed harder than the flaky pair, never harder
        # than clawback (0.4444).
        sessions, outcomes = bloc_with_exposure(RELIABLE)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **BASE)
        self.assertEqual(
            new["expected_coincidence_expected"],
            {p: 0.4 for p in PARTNERS})
        self.assertEqual(new["expected_coincidence_rho"],
                         {p: 0.4167 for p in PARTNERS})
        self.assertEqual(new["expected_coincidence_weights"],
                         {p: 0.5467 for p in PARTNERS})
        self.assertLess(new["expected_coincidence_rho"]["yolo"],
                        new["double_fault_rho"]["yolo"])

    def test_thin_exposure_shrinks_expected_toward_zero(self):
        # Faults are the only shared events: base rates read
        # 100%, but shrink exposed/(exposed+2) keeps some
        # charge -- 2 faults expected 1.0, excess 1, rho
        # 0.381; 4 faults expected 2.6667, rho 0.4, never
        # back to full relief on faults alone.
        for faults, expected, rho in ((2, 1.0, 0.381),
                                      (4, 2.6667, 0.4)):
            sessions, outcomes = bloc_with_faults(faults)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **BASE)
            self.assertEqual(
                new["expected_coincidence_expected"]["yolo"],
                expected)
            self.assertEqual(
                new["expected_coincidence_rho"]["yolo"], rho)

    def test_late_exposure_prices_nothing_back(self):
        sessions, outcomes = bloc_with_faults(4, at_day=7.5)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     **BASE)
        self.assertEqual(new["expected_coincidence_weights"],
                         {p: 0.5556 for p in PARTNERS})
        self.assertEqual(
            new["expected_coincidence_expected"]["yolo"], 0.0)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(ON,
                       expected_coincidence_baseline=True))
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(BASE,
                       expected_coincidence_baseline="yes"))
        out = dispatch(
            "senses_credibility",
            {"expected_coincidence_baseline": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch(
            "senses_credibility",
            {"expected_coincidence_baseline": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
