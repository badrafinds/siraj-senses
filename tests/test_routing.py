"""Trust routing: selective prediction over fused claims — accept
only corroborated + uncontradicted, abstention band, stakes-scaled."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, dispatch, fuse
from siraj_senses.routing import (accept_bar, evaluate_routing,
                                  route_claim, route_claims)


def claim(score, senses=2, events=("a", "b")):
    return {"kind": "k", "claim": "c", "score": score,
            "independent_senses": senses, "events": list(events)}


class Bar(unittest.TestCase):
    def test_cost_derived_bar(self):
        self.assertEqual(accept_bar(8.0, 1.0), 0.875)
        self.assertEqual(accept_bar(100.0, 1.0), 0.99)
        self.assertEqual(accept_bar(1.0, 1.0), 0.0)

    def test_bad_costs_and_stakes_raise(self):
        with self.assertRaises(ValueError):
            accept_bar(0)
        with self.assertRaises(ValueError):
            route_claim(claim(0.9), stakes="whatever")


class Decisions(unittest.TestCase):
    def test_strong_corroborated_accepts(self):
        r = route_claim(claim(0.95))
        self.assertEqual(r["decision"], "accept")

    def test_stakes_raise_the_bar(self):
        self.assertEqual(route_claim(claim(0.9), stakes="low")["decision"],
                         "accept")
        self.assertEqual(route_claim(claim(0.9), stakes="critical")["decision"],
                         "verify")

    def test_single_sense_never_accepts(self):
        r = route_claim(claim(0.99, senses=1), stakes="low")
        self.assertEqual(r["decision"], "verify")

    def test_abstention_band_and_floor(self):
        self.assertEqual(route_claim(claim(0.6))["decision"], "verify")
        self.assertEqual(route_claim(claim(0.3))["decision"], "abstain")

    def test_touching_conflict_blocks_unrelated_does_not(self):
        bad = [{"severity": 0.8, "events": ["a", "z"]}]
        self.assertEqual(route_claim(claim(0.99), bad)["decision"], "verify")
        far = [{"severity": 0.99, "events": ["x", "y"]}]
        r = route_claim(claim(0.99), far)
        self.assertEqual(r["decision"], "accept")
        self.assertIsNone(r["worst_touching_conflict"])

    def test_weak_conflict_does_not_block(self):
        weak = [{"severity": 0.3, "events": ["a"]}]
        self.assertEqual(route_claim(claim(0.99), weak)["decision"], "accept")


class Evaluation(unittest.TestCase):
    def test_coverage_and_selective_risk(self):
        decisions = route_claims([claim(0.99), claim(0.95),
                                  claim(0.6), claim(0.2)])
        out = evaluate_routing(decisions, [True, False, True, True])
        self.assertEqual(out["coverage"], 0.5)
        self.assertEqual(out["selective_risk"], 0.5)
        self.assertEqual((out["verified"], out["abstained"]), (1, 1))

    def test_no_accepts_risk_is_undefined_not_zero(self):
        out = evaluate_routing(route_claims([claim(0.2)]), [True])
        self.assertIsNone(out["selective_risk"])
        with self.assertRaises(ValueError):
            evaluate_routing([], [True])


class FuseIntegration(unittest.TestCase):
    def events(self):
        return [
            SenseEvent(Modality.VISION, "invoice", 0.94,
                       bbox=(0.1, 0.1, 0.9, 0.9), source="yolo"),
            SenseEvent(Modality.OCR, "text", 0.98, text="Total: 4,900 DZD",
                       bbox=(0.2, 0.7, 0.6, 0.8), source="paddleocr"),
            SenseEvent(Modality.VOICE_ACTIVITY, "voice", 1.0,
                       start=0.0, end=2.5, source="silero-vad-onnx"),
            SenseEvent(Modality.SPEECH, "speech", 1.0,
                       text="Read the total please", start=0.1, end=2.4,
                       source="whisper"),
        ]

    def test_fuse_routes_and_summarises(self):
        out = fuse(self.events())
        self.assertEqual(len(out["routing"]), len(out["corroboration"]))
        self.assertEqual(out["summary"]["accepted"], 2)
        self.assertEqual(out["summary"]["verify"], 0)

    def test_dispatch_stakes_and_bad_stakes_is_data(self):
        raw = [e.to_dict() for e in self.events()]
        out = dispatch("senses_fuse", {"events": raw, "stakes": "critical"})
        self.assertIn("routing", out)
        bad = dispatch("senses_fuse", {"events": raw, "stakes": "nope"})
        self.assertEqual(bad["error"], "bad_stakes")

    def test_bad_stakes_never_silent_even_with_no_claims(self):
        with self.assertRaises(ValueError):
            route_claims([], stakes="nope")
        self.assertEqual(route_claims([], stakes="high"), [])
        bad = dispatch("senses_fuse", {"events": [], "stakes": "nope"})
        self.assertEqual(bad["error"], "bad_stakes")


if __name__ == "__main__":
    unittest.main()
