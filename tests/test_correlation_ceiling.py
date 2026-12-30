"""Correlation ceiling: many labels, one witness."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_partner_diversity import DAY, NOW
from test_seeded_standing import run

PARTNERS = ("yolo", "detr", "owl")
ON = dict(seeded_standing=True, witness_diversity=True,
          correlation_ceiling=True)


def bloc_history(kind, count):
    """Partners are TEXT sources; their prior corroboration
    comes from a bloc (OCR+SPEECH always together), varied
    witnesses (never together), or the same two labels
    alternating (never together)."""
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for partner in PARTNERS:
        for i in range(count):
            ts = NOW + 3 * DAY + i * 3600
            evs = [SenseEvent(Modality.TEXT, "text", 0.5,
                              text="total 4900", source=partner,
                              ts=ts)]
            if kind == "bloc":
                evs += [
                    SenseEvent(Modality.OCR, "text", 0.84,
                               text="Total 4900",
                               bbox=(.2, .7, .6, .8),
                               source=f"bloc-ocr-{partner}",
                               ts=ts),
                    SenseEvent(Modality.SPEECH, "speech", 0.84,
                               text="total 4900",
                               source=f"bloc-asr-{partner}",
                               ts=ts)]
            elif kind == "varied":
                evs.append(SenseEvent(
                    Modality.OCR, "text", 0.84,
                    text="Total 4900", bbox=(.2, .7, .6, .8),
                    source=f"wit-{partner}-{i}", ts=ts))
            else:  # alternating: same labels, never together
                if i % 2 == 0:
                    evs.append(SenseEvent(
                        Modality.OCR, "text", 0.84,
                        text="Total 4900", bbox=(.2, .7, .6, .8),
                        source=f"alt-ocr-{partner}", ts=ts))
                else:
                    evs.append(SenseEvent(
                        Modality.SPEECH, "speech", 0.84,
                        text="total 4900",
                        source=f"alt-asr-{partner}", ts=ts))
            sessions.append(evs)
    for i, partner in enumerate(PARTNERS):
        d = 5 + i
        sessions.append([
            SenseEvent(Modality.TEXT, "text", 0.5,
                       text="total 4900", source=partner,
                       ts=NOW + d * DAY),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="new-ocr", ts=NOW + d * DAY)])
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


class CorrelationCeiling(unittest.TestCase):
    def test_off_by_default_witness_unchanged(self):
        sessions, outcomes = bloc_history("bloc", 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     seeded_standing=True,
                     witness_diversity=True)
        self.assertEqual(new["witness_diversity_weights"]
                         ["yolo"], 0.6)
        self.assertNotIn("correlation_ceiling_banked", new)

    def test_bloc_is_one_effective_witness(self):
        # Bloc x4: witnesses always together, Jaccard 1
        # shrunk 4/6 -> rho 0.6667, n_eff 1.2 of 2 labels,
        # substance 2.0 scaled to 1.2, weight 0.5238.
        sessions, outcomes = bloc_history("bloc", 4)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **ON)
        self.assertTrue(report["correlation_ceiling"])
        self.assertEqual(new["correlation_ceiling_rho"],
                         {p: 0.6667 for p in PARTNERS})
        self.assertEqual(new["correlation_ceiling_n_eff"],
                         {p: 1.2 for p in PARTNERS})
        self.assertEqual(new["correlation_ceiling_weights"],
                         {p: 0.5238 for p in PARTNERS})
        self.assertLess(new["correlation_ceiling_banked"],
                        new["witness_diversity_banked"])

    def test_recruiting_labels_hits_the_ceiling(self):
        # Bloc x20: rho 20/22 = 0.9091, n_eff 1.0476 --
        # near the 1/rho ceiling however long it runs;
        # substance floors at the solo rate (20 x 0.25),
        # weight 0.75, never below presence.
        sessions, outcomes = bloc_history("bloc", 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["correlation_ceiling_rho"]
                         ["yolo"], 0.9091)
        self.assertEqual(new["correlation_ceiling_n_eff"]
                         ["yolo"], 1.0476)
        self.assertEqual(new["correlation_ceiling_weights"]
                         ["yolo"], 0.75)
        self.assertLess(new["correlation_ceiling_weights"]
                        ["yolo"],
                        new["witness_diversity_weights"]
                        ["yolo"])

    def test_varied_witnesses_pay_full(self):
        # Witnesses never together: rho 0, n_eff = n,
        # ceiling bank equals witness bank exactly.
        sessions, outcomes = bloc_history("varied", 4)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["correlation_ceiling_rho"],
                         {p: 0.0 for p in PARTNERS})
        self.assertEqual(new["correlation_ceiling_n_eff"],
                         {p: 4.0 for p in PARTNERS})
        self.assertEqual(new["correlation_ceiling_weights"],
                         new["witness_diversity_weights"])
        self.assertEqual(new["correlation_ceiling_banked"],
                         new["witness_diversity_banked"])

    def test_same_labels_alternating_are_independent(self):
        # Rho comes from co-presence, never labels: the
        # same two witness labels alternating (never
        # together) price at rho 0, n_eff 2.
        sessions, outcomes = bloc_history("alternating", 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["correlation_ceiling_rho"]
                         ["yolo"], 0.0)
        self.assertEqual(new["correlation_ceiling_n_eff"]
                         ["yolo"], 2.0)
        self.assertEqual(new["correlation_ceiling_weights"],
                         new["witness_diversity_weights"])

    def test_young_journal_shrinks_toward_today(self):
        # One bloc session: rho shrunk to 1/3, n_eff 1.5,
        # substance 1.0 scaled to 0.75, weight 0.4667 --
        # a discount, not a conviction, on thin evidence.
        sessions, outcomes = bloc_history("bloc", 1)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["correlation_ceiling_rho"]
                         ["yolo"], 0.3333)
        self.assertEqual(new["correlation_ceiling_n_eff"]
                         ["yolo"], 1.5)
        self.assertEqual(new["correlation_ceiling_weights"]
                         ["yolo"], 0.4667)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = bloc_history("bloc", 2)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True,
                correlation_ceiling=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True, witness_diversity=True,
                correlation_ceiling="yes")
        out = dispatch("senses_credibility",
                       {"correlation_ceiling": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"correlation_ceiling": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
