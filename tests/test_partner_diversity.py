"""Partner-diversity forgiveness: one accomplice cannot farm it."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch

DAY = 86400.0
NOW = 1_800_000_000.0


def history(partners):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for i, partner in enumerate(partners):
        d = 5 + i
        sessions.append([
            SenseEvent(Modality.VISION, "invoice", 0.5,
                       bbox=(.1, .1, .9, .9), source=partner,
                       ts=NOW + d * DAY),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="new-ocr", ts=NOW + d * DAY)])
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


def run(partners, **kw):
    sessions, outcomes = history(partners)
    report = credibility_from_sessions(
        sessions, outcomes, now=NOW + (4 + len(partners)) * DAY,
        whitewash_guard=True, inheritance_forgiveness=True, **kw)
    return report, next(s for s in report["sources"]
                        if s["source"] == "new-ocr")


class PartnerDiversity(unittest.TestCase):
    def test_off_by_default_one_partner_clears_it(self):
        _, new = run(["yolo"] * 3)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertNotIn("partner_diversity_banked", new)

    def test_single_accomplice_stalls_at_half(self):
        report, new = run(["yolo"] * 3, partner_diversity=True)
        self.assertTrue(report["partner_diversity"])
        # Raw bank would clear it; diversity-weighted stalls.
        self.assertGreater(new["unique_proof_banked"], 1.0)
        self.assertEqual(new["partner_diversity_banked"], 0.5)
        self.assertEqual(new["forgiveness_partners"], 1)
        self.assertEqual(new["inheritance_forgiven"], 0.5)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_more_accomplice_sessions_never_pass_half(self):
        _, new = run(["yolo"] * 6, partner_diversity=True)
        self.assertGreater(new["unique_proof_banked"], 2.0)
        self.assertEqual(new["partner_diversity_banked"], 0.5)
        self.assertEqual(new["inheritance_forgiven"], 0.5)

    def test_varied_partners_unaffected(self):
        _, varied = run(["yolo", "detr", "owl"],
                        partner_diversity=True)
        _, raw = run(["yolo", "detr", "owl"])
        self.assertEqual(varied["partner_diversity_banked"],
                         varied["unique_proof_banked"])
        self.assertEqual(varied["forgiveness_partners"], 3)
        self.assertEqual(varied["inheritance_forgiven"], 1.0)
        self.assertEqual(varied["discount"], raw["discount"])
        self.assertEqual(varied["standing"],
                         "inheritance_forgiven")

    def test_new_partner_restores_full_rate(self):
        # Repeat decays/caps, then a fresh partner pays full:
        # 0.5 (yolo capped) + 0.42 (detr first) = 0.92.
        _, new = run(["yolo", "yolo", "detr"],
                     partner_diversity=True)
        self.assertAlmostEqual(new["partner_diversity_banked"],
                               0.92, places=4)
        self.assertEqual(new["forgiveness_partners"], 2)
        self.assertLess(new["inheritance_forgiven"], 1.0)

    def test_session_order_does_not_change_weighting(self):
        sessions, outcomes = history(["yolo", "yolo", "detr"])
        shuffled = list(reversed(sessions))
        report = credibility_from_sessions(
            shuffled, outcomes, now=NOW + 7 * DAY,
            whitewash_guard=True, inheritance_forgiveness=True,
            partner_diversity=True)
        new = next(s for s in report["sources"]
                   if s["source"] == "new-ocr")
        self.assertAlmostEqual(new["partner_diversity_banked"],
                               0.92, places=4)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history(["yolo", "yolo"])
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                partner_diversity=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness=True,
                partner_diversity="yes")
        out = dispatch("senses_credibility",
                       {"partner_diversity": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"partner_diversity": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
