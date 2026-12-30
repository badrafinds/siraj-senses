"""Inheritance forgiveness: probation paid in unique proof."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent
from siraj_senses.credibility import credibility_from_sessions
from siraj_senses.tools import dispatch

DAY = 86400.0
NOW = 1_800_000_000.0


def history(partner=0.5, days=(5, 6)):
    sessions = [[SenseEvent(Modality.OCR, "text", 0.82,
                            text="Total 4900", source="old-ocr",
                            ts=NOW + d * DAY)] for d in range(3)]
    for d in days:
        sessions.append([
            SenseEvent(Modality.VISION, "invoice", partner,
                       bbox=(.1, .1, .9, .9), source="yolo",
                       ts=NOW + d * DAY),
            SenseEvent(Modality.OCR, "text", 0.84,
                       text="Total 4900", bbox=(.2, .7, .6, .8),
                       source="new-ocr", ts=NOW + d * DAY)])
    outcomes = [{"source": "old-ocr", "verified": False,
                 "weight": 2.0, "ts": NOW + 2 * DAY}]
    return sessions, outcomes


def entry(report, source="new-ocr"):
    return next(s for s in report["sources"]
                if s["source"] == source)


def run(partner=0.5, days=(5, 6), **kw):
    sessions, outcomes = history(partner, days)
    return credibility_from_sessions(
        sessions, outcomes, now=NOW + max(days) * DAY,
        whitewash_guard=True, **kw)


class InheritanceForgiveness(unittest.TestCase):
    def test_off_by_default_penalty_is_static(self):
        new = entry(run())
        self.assertEqual(new["discount"], 0.9318)
        self.assertNotIn("inheritance_forgiven", new)
        self.assertNotIn("unique_proof_banked", new)

    def test_unique_proof_forgives_linearly(self):
        report = run(inheritance_forgiveness=True)
        new = entry(report)
        self.assertTrue(report["inheritance_forgiveness"])
        self.assertEqual(new["inherited_discount_from"], "old-ocr")
        self.assertAlmostEqual(new["unique_proof_banked"], 0.8304,
                               places=4)
        self.assertAlmostEqual(new["inheritance_forgiven"], 0.8304,
                               places=4)
        # Penalty 0.0682 shrinks by the forgiven fraction.
        self.assertAlmostEqual(
            new["discount"],
            1 - (1 - 0.9318) * (1 - new["inheritance_forgiven"]),
            places=4)
        self.assertEqual(new["discount"], 0.9884)
        self.assertEqual(new["standing"], "inherited_discount")

    def test_echo_agreement_forgives_almost_nothing(self):
        # Beside a near-certain partner, agreements are HIGHER
        # (shared pool) yet unique proof is ~0: no forgiveness.
        echo = entry(run(partner=0.99,
                         inheritance_forgiveness=True))
        genuine = entry(run(inheritance_forgiveness=True))
        self.assertGreater(echo["agreements"],
                           genuine["agreements"])
        self.assertLess(echo["inheritance_forgiven"], 0.02)
        self.assertLess(echo["discount"], 0.94)
        self.assertGreater(genuine["discount"], echo["discount"])

    def test_enough_unique_proof_clears_it(self):
        new = entry(run(days=(5, 6, 7),
                        inheritance_forgiveness=True))
        self.assertGreater(new["unique_proof_banked"], 1.0)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertEqual(new["discount"], 1.0)
        self.assertEqual(new["standing"], "inheritance_forgiven")
        # Still reported, never silent.
        self.assertEqual(new["inherited_discount_from"], "old-ocr")

    def test_forgiveness_never_boosts_past_own_record(self):
        # Candidate also refuted on its own: forgiveness can
        # only remove the inherited part, never manufacture 1.0.
        sessions, outcomes = history(days=(5, 6, 7))
        outcomes.append({"source": "new-ocr", "verified": False,
                         "weight": 2.0, "ts": NOW + 7 * DAY})
        report = credibility_from_sessions(
            sessions, outcomes, now=NOW + 7 * DAY,
            whitewash_guard=True, inheritance_forgiveness=True)
        new = entry(report)
        self.assertEqual(new["inheritance_forgiven"], 1.0)
        self.assertLess(new["discount"], 1.0)
        self.assertEqual(new["discount"],
                         new["discount_before_inheritance"])

    def test_banked_is_unique_not_shared_pool(self):
        new = entry(run(inheritance_forgiveness=True))
        # Default agreements pay the full score each session;
        # the bank holds only the leave-one-out part.
        self.assertLess(new["unique_proof_banked"],
                        new["agreements"] / 2)

    def test_invalid_dial_and_tool_wiring(self):
        sessions, outcomes = history()
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, inheritance_forgiveness=True)
        with self.assertRaises(ValueError):
            credibility_from_sessions(
                sessions, outcomes, whitewash_guard=True,
                inheritance_forgiveness="yes")
        out = dispatch("senses_credibility",
                       {"inheritance_forgiveness": "yes"})
        self.assertEqual(out["error"], "bad_request")
        out = dispatch("senses_credibility",
                       {"inheritance_forgiveness": True})
        self.assertEqual(out["error"], "bad_request")


if __name__ == "__main__":
    unittest.main()
