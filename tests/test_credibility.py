import pathlib, sys, tempfile, time, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.credibility import (credibility_discount,
                                      credibility_from_sessions,
                                      validate_discounts)
from siraj_senses.events import SenseEvent, Modality
from siraj_senses.fusion import fuse
from siraj_senses.journal import EventJournal
from siraj_senses.tools import dispatch, tool_schemas

NOW = 1_800_000_000.0


def _agree_session(ts=NOW, ocr_source="paddleocr"):
    return [SenseEvent(Modality.VISION, "invoice", .94,
                       bbox=(.1, .1, .9, .9), source="yolo", ts=ts),
            SenseEvent(Modality.OCR, "text", .98, text="Total 4900",
                       bbox=(.2, .7, .6, .8), source=ocr_source, ts=ts)]


def _conflict_session(ts=NOW):
    return [SenseEvent(Modality.OCR, "text", .95, text="Total 490",
                       source="paddleocr", ts=ts),
            SenseEvent(Modality.TEXT, "doc", .9, text="Total 4900",
                       source="markitdown", ts=ts)]


class DiscountMath(unittest.TestCase):
    def test_cold_start_is_neutral(self):
        self.assertEqual(credibility_discount(0, 0), 1.0)

    def test_history_never_boosts(self):
        self.assertEqual(credibility_discount(100, 0), 1.0)
        self.assertEqual(credibility_discount(5, 5), 1.0)

    def test_one_failure_barely_moves(self):
        d = credibility_discount(0, 1)
        self.assertGreater(d, 0.95)
        self.assertLess(d, 1.0)

    def test_repeat_offender_muted_toward_floor_never_silenced(self):
        d = credibility_discount(0, 100)
        self.assertGreaterEqual(d, 0.4)
        self.assertLess(d, 0.5)

    def test_more_evidence_same_rate_discounts_more(self):
        self.assertLess(credibility_discount(1, 9),
                        credibility_discount(0.1, 0.9))

    def test_bad_evidence_rejected(self):
        with self.assertRaises(ValueError):
            credibility_discount(-1, 0)
        with self.assertRaises(ValueError):
            validate_discounts({"x": 1.5})  # boost = faking
        with self.assertRaises(ValueError):
            validate_discounts({"x": 0})


class LearningFromSessions(unittest.TestCase):
    def test_agreement_credits_both_sources(self):
        report = credibility_from_sessions([_agree_session()], now=NOW)
        by = {s["source"]: s for s in report["sources"]}
        self.assertGreater(by["paddleocr"]["agreements"], 0)
        self.assertGreater(by["yolo"]["agreements"], 0)
        self.assertEqual(report["discounts"]["paddleocr"], 1.0)

    def test_self_agreement_earns_nothing(self):
        # Same source label on both senses: correlated bloc guard.
        session = _agree_session(ocr_source="yolo")
        report = credibility_from_sessions([session], now=NOW)
        self.assertEqual(report["sources"][0]["agreements"], 0)

    def test_conflict_debits_both_sides(self):
        report = credibility_from_sessions(
            [_conflict_session()] * 1, now=NOW)
        by = {s["source"]: s for s in report["sources"]}
        self.assertGreater(by["paddleocr"]["conflicts"], 0)
        self.assertGreater(by["markitdown"]["conflicts"], 0)

    def test_per_session_cap_blocks_farming(self):
        busy = _agree_session() * 20  # 20 claims, one session
        report = credibility_from_sessions([busy], now=NOW)
        for s in report["sources"]:
            self.assertLessEqual(s["agreements"], 1.0)

    def test_decay_fades_old_evidence(self):
        old = [_conflict_session(ts=NOW - 90 * 86400)] * 10
        fresh = credibility_from_sessions(
            [_conflict_session()] * 10, now=NOW)
        aged = credibility_from_sessions(old, now=NOW)
        self.assertGreater(aged["discounts"]["paddleocr"],
                           fresh["discounts"]["paddleocr"])

    def test_refuted_outcome_costs_double(self):
        report = credibility_from_sessions([], outcomes=[
            {"source": "a", "verified": True, "ts": NOW},
            {"source": "b", "verified": False, "ts": NOW}], now=NOW)
        by = {s["source"]: s for s in report["sources"]}
        self.assertEqual(by["a"]["agreements"], 1.0)
        self.assertEqual(by["b"]["conflicts"], 2.0)
        self.assertLess(by["b"]["discount"], 1.0)

    def test_bad_half_life_rejected(self):
        with self.assertRaises(ValueError):
            credibility_from_sessions([], half_life_days=0, now=NOW)


class FuseIntegration(unittest.TestCase):
    def test_discount_lowers_claim_and_blocks_accept(self):
        events = _agree_session()
        clean = fuse(events)
        discounted = fuse(events, credibility={"paddleocr": 0.4,
                                               "yolo": 0.4})
        self.assertLess(discounted["corroboration"][0]["score"],
                        clean["corroboration"][0]["score"])
        self.assertEqual(discounted["credibility_applied"],
                         {"paddleocr": 0.4, "yolo": 0.4})
        self.assertEqual(clean["credibility_applied"], {})

    def test_report_dict_accepted_directly(self):
        report = credibility_from_sessions(
            [_conflict_session()] * 20, now=NOW)
        out = fuse(_agree_session(), credibility=report)
        self.assertIn("paddleocr", out["credibility_applied"])

    def test_boost_discount_rejected_not_clamped(self):
        with self.assertRaises(ValueError):
            fuse(_agree_session(), credibility={"yolo": 2.0})


class JournalAndTools(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = f"{self.dir}/j.db"
        self.j = EventJournal(self.db)

    def tearDown(self):
        self.j.close()

    def test_journal_credibility_and_outcome_roundtrip(self):
        for i in range(5):
            self.j.record(_conflict_session(ts=time.time()),
                          session=f"s{i}")
        self.j.record_outcome("paddleocr", False, note="total wrong")
        report = self.j.credibility()
        by = {s["source"]: s for s in report["sources"]}
        self.assertEqual(by["paddleocr"]["outcomes"], 1)
        self.assertLess(by["paddleocr"]["discount"], 1.0)
        self.assertEqual(self.j.outcomes()[0]["note"], "total wrong")

    def test_outcome_validation(self):
        with self.assertRaises(ValueError):
            self.j.record_outcome("", True)
        with self.assertRaises(ValueError):
            self.j.record_outcome("x", True, weight=99)

    def test_tools_registered_and_dispatch(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_credibility", names)
        self.assertIn("senses_record_outcome", names)
        out = dispatch("senses_record_outcome",
                       {"source": "whisper", "verified": False,
                        "journal_path": self.db})
        self.assertTrue(out["recorded"])
        out = dispatch("senses_credibility",
                       {"journal_path": self.db})
        self.assertIn("whisper", out["discounts"])
        bad = dispatch("senses_record_outcome",
                       {"source": "whisper", "verified": "yes",
                        "journal_path": self.db})
        self.assertEqual(bad["error"], "bad_request")
        bad = dispatch("senses_fuse", {
            "events": [e.to_dict() for e in _agree_session()],
            "credibility": {"yolo": 1.5}})
        self.assertEqual(bad["error"], "bad_credibility")


if __name__ == "__main__":
    unittest.main()


class UniqueProof(unittest.TestCase):
    def _by(self, report):
        return {s["source"]: s for s in report["sources"]}

    def test_default_pays_full_score_to_each_source(self):
        by = self._by(credibility_from_sessions(
            [_agree_session()], now=NOW))
        self.assertGreater(by["yolo"]["agreements"], 0.9)
        self.assertGreater(by["paddleocr"]["agreements"], 0.9)

    def test_unique_proof_pays_only_leave_one_out(self):
        report = credibility_from_sessions(
            [_agree_session()], now=NOW, unique_proof=True)
        by = self._by(report)
        self.assertTrue(report["unique_proof"])
        # Shared pool earns nothing: both far below the 0.98+
        # score each banked by default, total under the score.
        self.assertLess(by["yolo"]["agreements"], 0.25)
        self.assertLess(by["paddleocr"]["agreements"], 0.25)
        self.assertLess(by["yolo"]["agreements"]
                        + by["paddleocr"]["agreements"], 0.5)

    def test_echo_pair_cannot_farm_over_sessions(self):
        sessions = [_agree_session()] * 10
        plain = self._by(credibility_from_sessions(
            sessions, now=NOW))
        unique = self._by(credibility_from_sessions(
            sessions, now=NOW, unique_proof=True))
        self.assertGreater(plain["yolo"]["agreements"], 9.0)
        self.assertLess(unique["yolo"]["agreements"],
                        plain["yolo"]["agreements"] / 4)

    def test_conflict_debit_split_by_shapley_share(self):
        by = self._by(credibility_from_sessions(
            [_conflict_session()], now=NOW, unique_proof=True))
        total = (by["paddleocr"]["conflicts"]
                 + by["markitdown"]["conflicts"])
        self.assertAlmostEqual(total, 0.9, places=3)  # conserved
        self.assertGreater(by["paddleocr"]["conflicts"],
                           by["markitdown"]["conflicts"])

    def test_verified_outcome_still_pays_in_full(self):
        by = self._by(credibility_from_sessions(
            [], outcomes=[{"source": "a", "verified": True,
                           "ts": NOW}],
            now=NOW, unique_proof=True))
        self.assertEqual(by["a"]["agreements"], 1.0)

    def test_unique_proof_must_be_bool(self):
        with self.assertRaises(ValueError):
            credibility_from_sessions([], now=NOW, unique_proof=1)
