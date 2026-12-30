"""Double-fault clawback: theatrical splits that still fail
together earn nothing."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS
from test_dissent_proven import ON, bloc_with_dissent
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run

CLAW = dict(ON, double_fault_clawback=True)


def bloc_with_faults(faults, at_day=4.5, verified=False,
                     same_ts=True):
    """Bloc x4 + 4 splits, plus verified outcomes refuting
    both bloc witnesses at one timestamp per fault, before
    the partners corroborate the candidate."""
    sessions, outcomes = bloc_with_dissent(4, 4)
    for partner in PARTNERS:
        for i in range(faults):
            ts = NOW + at_day * DAY + i * 3600
            outcomes.append({
                "source": f"bloc-ocr-{partner}",
                "verified": verified, "weight": 1.0, "ts": ts})
            outcomes.append({
                "source": f"bloc-asr-{partner}",
                "verified": verified, "weight": 1.0,
                "ts": ts if same_ts else ts + 60})
    return sessions, outcomes


class DoubleFaultClawback(unittest.TestCase):
    def test_off_by_default_dissent_unchanged(self):
        sessions, outcomes = bloc_with_faults(4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["dissent_proven_weights"]["yolo"],
                         0.5556)
        self.assertNotIn("double_fault_banked", new)

    def test_no_faults_keeps_dissent_exactly(self):
        sessions, outcomes = bloc_with_faults(0)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **CLAW)
        self.assertTrue(report["double_fault_clawback"])
        self.assertEqual(new["double_fault_faults"],
                         {p: 0 for p in PARTNERS})
        self.assertEqual(new["double_fault_weights"],
                         new["dissent_proven_weights"])
        self.assertEqual(new["double_fault_banked"],
                         new["dissent_proven_banked"])

    def test_each_fault_claws_back_one_credit(self):
        # 4 splits - 2 faults = 2 effective: rho 0.6667 x
        # 4/(4+2) = 0.4444, n_eff 1.3846, weight 0.5439 --
        # between ceiling 0.5238 and full relief 0.5556.
        sessions, outcomes = bloc_with_faults(2)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **CLAW)
        self.assertEqual(new["double_fault_rho"],
                         {p: 0.4444 for p in PARTNERS})
        self.assertEqual(new["double_fault_n_eff"],
                         {p: 1.3846 for p in PARTNERS})
        self.assertEqual(new["double_fault_weights"],
                         {p: 0.5439 for p in PARTNERS})
        self.assertEqual(new["double_fault_faults"],
                         {p: 2 for p in PARTNERS})
        self.assertLess(new["double_fault_banked"],
                        new["dissent_proven_banked"])

    def test_faults_at_or_above_dissent_restore_ceiling(self):
        # 4 faults erase 4 splits; 9 faults cannot push rho
        # above the ceiling -- clawback restores, never adds.
        for faults in (4, 9):
            sessions, outcomes = bloc_with_faults(faults)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **CLAW)
            self.assertEqual(new["double_fault_rho"]["yolo"],
                             0.6667)
            self.assertEqual(new["double_fault_weights"],
                             new["correlation_ceiling_weights"])
            self.assertEqual(new["double_fault_banked"],
                             new["correlation_ceiling_banked"])

    def test_late_faults_claw_nothing_back(self):
        # Faults journaled after the candidate sessions price
        # as-of: relief already banked is never repriced.
        sessions, outcomes = bloc_with_faults(4, at_day=7.5)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **CLAW)
        self.assertEqual(new["double_fault_weights"]["yolo"],
                         0.5556)
        self.assertEqual(new["double_fault_faults"]["yolo"], 0)

    def test_only_coincident_refutation_counts(self):
        # Refuted at different timestamps, or verified
        # together: no shared failure, no clawback.
        for kw in (dict(same_ts=False), dict(verified=True)):
            sessions, outcomes = bloc_with_faults(4, **kw)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **CLAW)
            self.assertEqual(
                new["double_fault_weights"]["yolo"], 0.5556)
            self.assertEqual(
                new["double_fault_faults"]["yolo"], 0)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_faults(1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True, witness_diversity=True,
                correlation_ceiling=True,
                double_fault_clawback=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                **dict(ON, double_fault_clawback="yes"))
        out = dispatch("senses_credibility",
                       {"double_fault_clawback": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"double_fault_clawback": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
