"""Whitewashing fingerprint: relabelling cannot launder a record."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch

DAY = 86400.0
NOW = 1_800_000_000.0


def ocr(source, day, conf=0.82, label="text"):
    return [SenseEvent(Modality.OCR, label, conf, text="Total 4900",
                       source=source, ts=NOW + day * DAY)]


def history(cand_conf=0.84, cand_label="text", cand_days=(5, 6),
            pred_sessions=3):
    sessions = [ocr("old-ocr", d) for d in range(pred_sessions)]
    sessions += [ocr("new-ocr", d, cand_conf, cand_label)
                 for d in cand_days]
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


def entry(report, source):
    return next(s for s in report["sources"]
                if s["source"] == source)


class WhitewashGuard(unittest.TestCase):
    def test_off_by_default_relabel_is_clean(self):
        sessions, outcomes = history()
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY)
        self.assertLess(entry(report, "old-ocr")["discount"], 1.0)
        self.assertEqual(entry(report, "new-ocr")["discount"], 1.0)
        self.assertNotIn("inherited_discount_from",
                         entry(report, "new-ocr"))
        self.assertNotIn("whitewash_guard", report)

    def test_relabel_inherits_half_the_penalty(self):
        sessions, outcomes = history()
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY,
            whitewash_guard=True)
        old = entry(report, "old-ocr")["discount"]
        new = entry(report, "new-ocr")
        self.assertEqual(new["inherited_discount_from"], "old-ocr")
        self.assertEqual(new["discount_before_inheritance"], 1.0)
        self.assertAlmostEqual(new["discount"],
                               1 - 0.5 * (1 - old), places=4)
        self.assertLess(new["discount"], 1.0)
        self.assertGreater(new["discount"], old)
        self.assertEqual(report["discounts"]["new-ocr"],
                         new["discount"])
        self.assertIn("modality", new["fingerprint_axes"])
        self.assertGreaterEqual(len(new["fingerprint_axes"]), 2)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_genuinely_different_model_starts_clean(self):
        # Same modality only: different confidence and labels.
        sessions, outcomes = history(cand_conf=0.5,
                                     cand_label="receipt")
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY,
            whitewash_guard=True)
        new = entry(report, "new-ocr")
        self.assertEqual(new["discount"], 1.0)
        self.assertNotIn("inherited_discount_from", new)

    def test_concurrent_label_starts_clean(self):
        sessions, outcomes = history(cand_days=(1, 2))
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY,
            whitewash_guard=True)
        self.assertEqual(entry(report, "new-ocr")["discount"], 1.0)

    def test_stale_predecessor_does_not_reach(self):
        sessions, outcomes = history(cand_days=(40, 41))
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 41 * DAY,
            whitewash_guard=True)
        self.assertEqual(entry(report, "new-ocr")["discount"], 1.0)

    def test_thin_predecessor_history_does_not_convict(self):
        sessions, outcomes = history(pred_sessions=2)
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY,
            whitewash_guard=True)
        self.assertEqual(entry(report, "new-ocr")["discount"], 1.0)

    def test_verified_ground_truth_exempts(self):
        sessions, outcomes = history()
        outcomes.append({"source": "new-ocr", "verified": True,
                         "weight": 1.0, "ts": NOW + 6 * DAY})
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 6 * DAY,
            whitewash_guard=True)
        new = entry(report, "new-ocr")
        self.assertEqual(new["discount"], 1.0)
        self.assertNotIn("inherited_discount_from", new)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history()
        with self.assertRaises(ValueError):
            credibility_from_sessions(sessions, outcomes,
                                      whitewash_guard="yes")
        out = dispatch("senses_credibility",
                       {"whitewash_guard": "yes"})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
