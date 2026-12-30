"""Dissent-proven independence: a bloc that sometimes
splits has proven it can err differently."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_correlation_ceiling import PARTNERS, bloc_history
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run

ON = dict(seeded_standing=True, witness_diversity=True,
          correlation_ceiling=True,
          dissent_proven_independence=True)


def bloc_with_dissent(count, dissent):
    """Bloc history plus journaled conflicts between the two
    bloc witnesses (OCR 4900 vs speech 9999) before the
    partners corroborate the candidate."""
    sessions, outcomes = bloc_history("bloc", count)
    splits = []
    for partner in PARTNERS:
        for i in range(dissent):
            ts = NOW + 4 * DAY + i * 3600
            splits.append([
                SenseEvent(Modality.OCR, "text", 0.9,
                           text="Total 4900",
                           bbox=(.2, .7, .6, .8),
                           source=f"bloc-ocr-{partner}", ts=ts),
                SenseEvent(Modality.SPEECH, "speech", 0.9,
                           text="total 9999",
                           source=f"bloc-asr-{partner}", ts=ts)])
    return sessions[:-3] + splits + sessions[-3:], outcomes


class DissentProven(unittest.TestCase):
    def test_off_by_default_ceiling_unchanged(self):
        sessions, outcomes = bloc_with_dissent(4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     seeded_standing=True,
                     witness_diversity=True,
                     correlation_ceiling=True)
        self.assertEqual(new["correlation_ceiling_weights"]
                         ["yolo"], 0.5238)
        self.assertNotIn("dissent_proven_banked", new)

    def test_never_splits_keeps_ceiling_exactly(self):
        # No journaled dissent: rho_adj == rho, bank equals
        # the ceiling bank to the digit.
        sessions, outcomes = bloc_with_dissent(4, 0)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **ON)
        self.assertTrue(report["dissent_proven_independence"])
        self.assertEqual(new["dissent_proven_rho"],
                         {p: 0.6667 for p in PARTNERS})
        self.assertEqual(new["dissent_proven_dissent"],
                         {p: 0 for p in PARTNERS})
        self.assertEqual(new["dissent_proven_weights"],
                         new["correlation_ceiling_weights"])
        self.assertEqual(new["dissent_proven_banked"],
                         new["correlation_ceiling_banked"])

    def test_splitting_earns_back_witnesses(self):
        # Bloc x4 + 4 splits: rho 0.6667 x 4/(4+4) = 0.3333,
        # n_eff 1.5 of 2, weight 0.5556 -- relief, auditable.
        sessions, outcomes = bloc_with_dissent(4, 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["dissent_proven_rho"],
                         {p: 0.3333 for p in PARTNERS})
        self.assertEqual(new["dissent_proven_n_eff"],
                         {p: 1.5 for p in PARTNERS})
        self.assertEqual(new["dissent_proven_weights"],
                         {p: 0.5556 for p in PARTNERS})
        self.assertEqual(new["dissent_proven_dissent"],
                         {p: 4 for p in PARTNERS})
        self.assertGreater(new["dissent_proven_banked"],
                           new["correlation_ceiling_banked"])

    def test_relief_is_discount_only_never_above_witness(self):
        # 12 splits: rho 0.1667, n_eff 1.7143, weight 0.5758
        # -- still under the witness-diversity 0.6; dissent
        # relief can never manufacture substance.
        sessions, outcomes = bloc_with_dissent(4, 12)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["dissent_proven_rho"]["yolo"],
                         0.1667)
        self.assertEqual(new["dissent_proven_weights"]["yolo"],
                         0.5758)
        self.assertLess(new["dissent_proven_weights"]["yolo"],
                        new["witness_diversity_weights"]["yolo"])

    def test_dissent_after_the_fact_buys_nothing(self):
        # Splits journaled only after the candidate session
        # price as-of: relief is never retroactive.
        sessions, outcomes = bloc_history("bloc", 4)
        splits = []
        for partner in PARTNERS:
            ts = NOW + 7 * DAY
            splits.append([
                SenseEvent(Modality.OCR, "text", 0.9,
                           text="Total 4900",
                           bbox=(.2, .7, .6, .8),
                           source=f"bloc-ocr-{partner}", ts=ts),
                SenseEvent(Modality.SPEECH, "speech", 0.9,
                           text="total 9999",
                           source=f"bloc-asr-{partner}", ts=ts)])
        _, new = run(sessions + splits, outcomes,
                     NOW + 8 * DAY, **ON)
        self.assertEqual(new["dissent_proven_weights"]["yolo"],
                         0.5238)
        self.assertEqual(new["dissent_proven_dissent"]["yolo"],
                         0)

    def test_staged_dissent_costs_both_sides(self):
        # Farming independence is paid in scrutiny: each
        # staged split debits both witnesses' conflict tally.
        sessions, outcomes = bloc_with_dissent(4, 4)
        report, _ = run(sessions, outcomes, NOW + 8 * DAY,
                        **ON)
        by = {s["source"]: s for s in report["sources"]}
        self.assertGreater(by["bloc-ocr-yolo"]["conflicts"], 2.0)
        self.assertEqual(by["bloc-ocr-yolo"]["conflicts"],
                         by["bloc-asr-yolo"]["conflicts"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_with_dissent(2, 1)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True, witness_diversity=True,
                dissent_proven_independence=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True, witness_diversity=True,
                correlation_ceiling=True,
                dissent_proven_independence="yes")
        out = dispatch("senses_credibility",
                       {"dissent_proven_independence": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"dissent_proven_independence": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
