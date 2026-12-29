"""Shapley sense credit: which sense actually made the claim,
with conservation -- credits sum to the uncapped score."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse, shapley_sense_credit
from siraj_senses.tools import dispatch


def seen(vision=0.9, ocr=0.8):
    return [SenseEvent(Modality.VISION, "invoice", vision,
                       bbox=(0, 0, 1, 1)),
            SenseEvent(Modality.OCR, "text", ocr,
                       text="Total: 4,900 DZD",
                       bbox=(0.2, 0.7, 0.6, 0.8))]


class SenseCredit(unittest.TestCase):
    def test_off_by_default_exactly(self):
        claim = fuse(seen())["corroboration"][0]
        self.assertEqual(claim["score"], 0.98)
        self.assertNotIn("sense_credit", claim)
        self.assertNotIn("_effective", claim)

    def test_credits_sum_to_score(self):
        claim = fuse(seen(), sense_credit=True)["corroboration"][0]
        self.assertEqual(claim["sense_credit"],
                         {"ocr": 0.44, "vision": 0.54})
        self.assertAlmostEqual(sum(claim["sense_credit"].values()),
                               claim["score"], places=4)
        self.assertEqual(claim["dominant_sense"], "vision")
        self.assertEqual(claim["riding_along_senses"], [])
        # Cooperation V(AB)-V(A)-V(B) = -0.9*0.8: redundancy priced.
        self.assertEqual(claim["cooperation"], {"ocr+vision": -0.72})

    def test_equal_senses_equal_credit_dummy_zero(self):
        credit = shapley_sense_credit({"a": 0.9, "b": 0.9, "c": 0.0})
        self.assertEqual(credit, {"a": 0.495, "b": 0.495, "c": 0.0})

    def test_riding_along_exposed(self):
        # OCR discounted to near-nothing by learned credibility
        # beside vision 0.99: present, but marginal credit under
        # 5% -- silently unimodal, now named.
        events = seen(0.99, 0.8)
        events[1].source = "flaky-ocr"
        claim = fuse(events, sense_credit=True,
                     credibility={"flaky-ocr": 0.05}
                     )["corroboration"][0]
        self.assertEqual(claim["riding_along_senses"], ["ocr"])
        self.assertLess(claim["credit_share"]["ocr"], 0.05)

    def test_credit_is_uncapped_ledger_with_vacuity(self):
        # Credit decomposes the uncapped score; vacuity caps the
        # routed score. Both ledgers on one claim, neither fudged.
        out = fuse(seen(), expected_modalities={
            "vision": 0.4, "ocr": 0.4, "speech": 0.2},
            per_claim_vacuity=True, sense_credit=True)
        claim = out["corroboration"][0]
        self.assertAlmostEqual(sum(claim["sense_credit"].values()),
                               claim["uncapped_score"], places=4)
        self.assertIn("vacuity", claim)

    def test_numeric_claim_credit(self):
        events = [SenseEvent(Modality.OCR, "t", 0.9,
                             text="Total: 4900", source="ocr-a"),
                  SenseEvent(Modality.TEXT, "d", 0.9,
                             text="Total: 4900", source="doc-a")]
        claim = fuse(events, sense_credit=True)["corroboration"][0]
        self.assertEqual(claim["kind"], "numeric_slot_agreement")
        self.assertAlmostEqual(sum(claim["sense_credit"].values()),
                               claim["score"], places=4)

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            fuse(seen(), sense_credit="yes")
        for bad in ({}, {"a": 1.5}, {"a": True}, {"a": "x"}, []):
            with self.assertRaises(ValueError):
                shapley_sense_credit(bad)

    def test_tool_wiring(self):
        out = dispatch("senses_fuse", {
            "events": [e.to_dict() for e in seen()],
            "sense_credit": True})
        self.assertEqual(out["corroboration"][0]["sense_credit"],
                         {"ocr": 0.44, "vision": 0.54})
        bad = dispatch("senses_fuse", {
            "events": [], "sense_credit": "yes"})
        self.assertEqual(bad["error"], "bad_expected_modalities")


if __name__ == "__main__":
    unittest.main()
