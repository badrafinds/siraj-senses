"""Seeded standing: presence is not substance."""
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
        inheritance_forgiveness=True, partner_diversity=True,
        partner_standing=True, **kw)
    return report, next(s for s in report["sources"]
                        if s["source"] == "new-ocr")


def solo(partner, count, start_day=3):
    return [[SenseEvent(Modality.VISION, "invoice", 0.5,
                         bbox=(.1, .1, .9, .9), source=partner,
                         ts=NOW + start_day * DAY + i * 3600)]
            for i in range(count)]


def corroborated(partner, count, start_day=3):
    out = []
    for i in range(count):
        ts = NOW + start_day * DAY + i * 3600
        out.append([
            SenseEvent(Modality.VISION, "invoice", 0.5,
                       bbox=(.1, .1, .9, .9), source=partner,
                       ts=ts),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="witness-" + partner, ts=ts)])
    return out


def contradicted(partner, count, start_day=3):
    out = []
    for i in range(count):
        ts = NOW + start_day * DAY + i * 3600
        out.append([
            SenseEvent(Modality.OCR, "text", 0.9,
                       text="Total 4900", source=partner, ts=ts),
            SenseEvent(Modality.OCR, "text", 0.9,
                       text="Total 9999",
                       source="rival-" + partner, ts=ts)])
    return out


def with_history(fn, count):
    sessions, outcomes = history(["yolo", "detr", "owl"])
    for partner in ("yolo", "detr", "owl"):
        sessions += fn(partner, count)
    return sessions, outcomes


class SeededStanding(unittest.TestCase):
    def test_off_by_default_standing_unchanged(self):
        sessions, outcomes = with_history(solo, 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY)
        self.assertEqual(new["partner_standing_banked"], 1.0987)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertNotIn("seeded_standing_banked", new)

    def test_solo_seeding_no_longer_clears_it(self):
        # 20 solo appearances read as "established" (0.913)
        # under standing; substance-weighted they are 5.0
        # (20 x 0.25), weight 0.75, and probation stalls.
        sessions, outcomes = with_history(solo, 20)
        report, new = run(sessions, outcomes, NOW + 8 * DAY,
                          seeded_standing=True)
        self.assertTrue(report["seeded_standing"])
        self.assertEqual(new["partner_standing_weights"]["yolo"],
                         0.913)
        self.assertEqual(new["seeded_standing_weights"],
                         {"detr": 0.75, "owl": 0.75, "yolo": 0.75})
        self.assertEqual(new["seeded_standing_banked"], 0.9025)
        self.assertLess(new["inheritance_forgiven"], 1.0)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_corroborated_history_pays_full_substance(self):
        sessions, outcomes = with_history(corroborated, 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     seeded_standing=True)
        self.assertEqual(new["seeded_standing_weights"]["yolo"],
                         0.913)
        self.assertEqual(new["seeded_standing_banked"],
                         new["partner_standing_banked"])
        self.assertEqual(new["inheritance_forgiven"], 1.0)

    def test_seeding_costs_four_times_the_sessions(self):
        # 20 solo sessions buy exactly the weight of 5
        # corroborated ones: same weighted count, 4x cost.
        sessions, outcomes = with_history(solo, 20)
        _, seeded = run(sessions, outcomes, NOW + 8 * DAY,
                        seeded_standing=True)
        sessions, outcomes = with_history(corroborated, 5)
        _, earned = run(sessions, outcomes, NOW + 8 * DAY,
                        seeded_standing=True)
        self.assertEqual(seeded["seeded_standing_weights"],
                         earned["seeded_standing_weights"])

    def test_contradicted_history_counts_half(self):
        # Survived scrutiny is evidence, priced between solo
        # presence and corroboration: 20 x 0.5 = 10, 11/13.
        sessions, outcomes = with_history(contradicted, 20)
        _, new = run(sessions, outcomes, NOW + 8 * DAY,
                     seeded_standing=True)
        self.assertEqual(new["seeded_standing_weights"]["yolo"],
                         0.8462)
        self.assertEqual(new["seeded_standing_banked"], 1.0182)

    def test_floor_and_co_presence_unchanged(self):
        # Fresh partners still corroborate at the 1/3 floor,
        # and substance earned beside the candidate (one
        # accomplice x6) builds no seeded standing either.
        sessions, outcomes = history(["a", "b", "c"])
        _, new = run(sessions, outcomes, NOW + 7 * DAY,
                     seeded_standing=True)
        self.assertEqual(set(new["seeded_standing_weights"]
                             .values()), {0.3333})
        self.assertGreater(new["seeded_standing_banked"], 0)
        sessions, outcomes = history(["yolo"] * 6)
        _, new = run(sessions, outcomes, NOW + 10 * DAY,
                     seeded_standing=True)
        self.assertEqual(new["seeded_standing_weights"],
                         {"yolo": 0.3333})

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history(["a", "b"])
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, seeded_standing=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity=True, partner_standing=True,
                seeded_standing="yes")
        out = dispatch("senses_credibility",
                       {"seeded_standing": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"seeded_standing": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
