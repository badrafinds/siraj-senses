"""Partner standing: novelty is not independence."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch
from test_partner_diversity import history, DAY, NOW


def run(sessions, outcomes, now, **kw):
    report = credibility_from_sessions(
        sessions, outcomes, now=now, whitewash_guard=True,
        inheritance_forgiveness=True, partner_diversity=True, **kw)
    return report, next(s for s in report["sources"]
                        if s["source"] == "new-ocr")


def solo(partner, count, start_day):
    return [[SenseEvent(Modality.VISION, "invoice", 0.5,
                         bbox=(.1, .1, .9, .9), source=partner,
                         ts=NOW + start_day * DAY + i * 3600)]
            for i in range(count)]


class PartnerStanding(unittest.TestCase):
    def test_off_by_default_diversity_unchanged(self):
        sessions, outcomes = history(["a", "b", "c"])
        _, new = run(sessions, outcomes, NOW + 7 * DAY)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertNotIn("partner_standing_banked", new)

    def test_rotating_fresh_sockpuppets_stall(self):
        sessions, outcomes = history(["a", "b", "c"])
        report, new = run(sessions, outcomes, NOW + 7 * DAY,
                          partner_standing=True)
        self.assertTrue(report["partner_standing"])
        # Diversity alone clears it; standing prices each fresh
        # label at 1/3, so rotation banks a third of the raw.
        self.assertEqual(new["partner_diversity_banked"], 1.2314)
        self.assertEqual(new["partner_standing_banked"], 0.4105)
        self.assertEqual(new["partner_standing_weights"],
                         {"a": 0.3333, "b": 0.3333, "c": 0.3333})
        self.assertLess(new["inheritance_forgiven"], 0.5)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_established_partners_clear_it(self):
        sessions, outcomes = history(["yolo", "detr", "owl"])
        for partner in ("yolo", "detr", "owl"):
            sessions += solo(partner, 20, 3)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     partner_standing=True)
        self.assertEqual(new["partner_standing_weights"]["yolo"],
                         0.913)
        self.assertGreater(new["partner_standing_banked"], 1.0)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertEqual(new["standing"], "inheritance_forgiven")

    def test_standing_grows_with_independent_history(self):
        banked = []
        for prior in (0, 2, 5, 8):
            sessions, outcomes = history(["yolo", "detr", "owl"])
            for partner in ("yolo", "detr", "owl"):
                sessions += solo(partner, prior, 3)
            _, new = run(sessions, outcomes, NOW + 8 * DAY,
                         partner_standing=True)
            banked.append(new["partner_standing_banked"])
        self.assertEqual(banked, sorted(banked))
        self.assertGreater(banked[0], 0)  # floored, never zero

    def test_co_presence_builds_no_standing(self):
        # One accomplice corroborating repeatedly earns no
        # independent history beside the candidate: weight
        # stays 1/3 however many sessions it farms.
        sessions, outcomes = history(["yolo"] * 6)
        _, new = run(sessions, outcomes, NOW + 10 * DAY,
                     partner_standing=True)
        self.assertEqual(new["partner_standing_weights"],
                         {"yolo": 0.3333})
        self.assertLess(new["partner_standing_banked"], 0.5)

    def test_future_history_launders_nothing(self):
        # Partner history after the corroboration does not
        # retroactively raise its weight (as-of reading).
        sessions, outcomes = history(["a", "b", "c"])
        for partner in ("a", "b", "c"):
            sessions += solo(partner, 20, 9)
        _, new = run(sessions, outcomes, NOW + 12 * DAY,
                     partner_standing=True)
        self.assertEqual(set(new["partner_standing_weights"]
                             .values()), {0.3333})
        self.assertLess(new["inheritance_forgiven"], 0.5)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history(["a", "b"])
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing="yes")
        out = dispatch("senses_credibility",
                       {"partner_standing": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"partner_standing": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
