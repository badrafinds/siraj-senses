"""Witness diversity: one witness repeated is not many."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_partner_diversity import history, DAY, NOW
from test_seeded_standing import (run, solo, corroborated,
                                  contradicted, with_history)


def varied(partner, count, start_day=3):
    out = []
    for i in range(count):
        ts = NOW + start_day * DAY + i * 3600
        out.append([
            SenseEvent(Modality.VISION, "invoice", 0.5,
                       bbox=(.1, .1, .9, .9), source=partner,
                       ts=ts),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source=f"witness-{partner}-{i}", ts=ts)])
    return out


ON = dict(seeded_standing=True, witness_diversity=True)


class WitnessDiversity(unittest.TestCase):
    def test_off_by_default_seeded_unchanged(self):
        sessions, outcomes = with_history(corroborated, 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     seeded_standing=True)
        self.assertEqual(new["seeded_standing_banked"], 1.0987)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertNotIn("witness_diversity_banked", new)

    def test_sockpuppet_pair_no_longer_clears_it(self):
        # Each partner corroborated 20x by the SAME witness:
        # substance 1 + 0.5 + 0.25*18 = 6.0, weight 7/9,
        # probation stalls instead of clearing at 1.0987.
        sessions, outcomes = with_history(corroborated, 20)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          **ON)
        self.assertTrue(report["witness_diversity"])
        self.assertEqual(new["seeded_standing_weights"]["yolo"],
                         0.913)
        self.assertEqual(new["witness_diversity_weights"],
                         {"detr": 0.7778, "owl": 0.7778,
                          "yolo": 0.7778})
        self.assertEqual(new["witness_diversity_banked"], 0.9359)
        self.assertLess(new["inheritance_forgiven"], 1.0)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_varied_witnesses_pay_full_substance(self):
        sessions, outcomes = with_history(varied, 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(new["witness_diversity_weights"]["yolo"],
                         0.913)
        self.assertEqual(new["witness_diversity_banked"],
                         new["seeded_standing_banked"])
        self.assertEqual(new["inheritance_forgiven"], 1.0)

    def test_repeat_decay_floored_genuine_rig_progresses(self):
        # Same witness every session (the common two-sense
        # rig): x2 substance 1.5 -> 0.5556, x5 substance
        # 2.25 -> 0.619, x20 substance 6.0 -> 0.7778. Decay
        # floors at the solo rate, never below presence.
        weights = {}
        for count in (2, 5, 20):
            sessions, outcomes = with_history(corroborated,
                                              count)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **ON)
            weights[count] = \
                new["witness_diversity_weights"]["yolo"]
        self.assertEqual(weights, {2: 0.5556, 5: 0.619,
                                   20: 0.7778})

    def test_solo_and_contradicted_unchanged(self):
        for fn, weight, banked in ((solo, 0.75, 0.9025),
                                   (contradicted, 0.8462,
                                    1.0182)):
            sessions, outcomes = with_history(fn, 20)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         **ON)
            self.assertEqual(
                new["witness_diversity_weights"]["yolo"], weight)
            self.assertEqual(new["witness_diversity_banked"],
                             banked)
            self.assertEqual(new["witness_diversity_banked"],
                             new["seeded_standing_banked"])

    def test_floor_and_co_presence_unchanged(self):
        sessions, outcomes = history(["a", "b", "c"])
        _, new = run(sessions, outcomes, NOW + 7 * DAY, **ON)
        self.assertEqual(set(new["witness_diversity_weights"]
                             .values()), {0.3333})
        self.assertGreater(new["witness_diversity_banked"], 0)
        sessions, outcomes = history(["yolo"] * 6)
        _, new = run(sessions, outcomes, NOW + 10 * DAY, **ON)
        self.assertEqual(new["witness_diversity_weights"],
                         {"yolo": 0.3333})

    def test_same_witness_costs_more_than_varied(self):
        # 20 same-witness sessions buy the weight of 6 varied
        # ones (substance 6.0 either way): the pair must work
        # ~3.3x as long for the same standing.
        sessions, outcomes = with_history(corroborated, 20)
        _, pair = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        sessions, outcomes = with_history(varied, 6)
        _, earned = run(sessions, outcomes, NOW + 8 * DAY, **ON)
        self.assertEqual(pair["witness_diversity_weights"],
                         earned["witness_diversity_weights"])

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history(["a", "b"])
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                witness_diversity=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing=True, witness_diversity="yes")
        out = dispatch("senses_credibility",
                       {"witness_diversity": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"witness_diversity": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
