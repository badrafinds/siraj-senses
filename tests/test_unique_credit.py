"""Unique-credit / shared-pool ledger: Shapley splits fairly,
unique credit says what vanishes if a sense does."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import (Modality, SenseEvent, fuse,
                          unique_sense_credit)
from siraj_senses.tools import dispatch


def seen(vision=0.9, ocr=0.8):
    return [SenseEvent(Modality.VISION, "invoice", vision,
                       bbox=(0, 0, 1, 1)),
            SenseEvent(Modality.OCR, "text", ocr,
                       text="Total: 4,900 DZD",
                       bbox=(0.2, 0.7, 0.6, 0.8))]


class UniqueCredit(unittest.TestCase):
    def test_off_by_default_exactly(self):
        claim = fuse(seen())["corroboration"][0]
        self.assertNotIn("unique_credit", claim)
        self.assertNotIn("shared_pool", claim)

    def test_leave_one_out_numbers(self):
        # Score 0.98; without vision 0.8, without ocr 0.9.
        claim = fuse(seen(), sense_credit=True)["corroboration"][0]
        self.assertEqual(claim["unique_credit"],
                         {"ocr": 0.08, "vision": 0.18})
        self.assertEqual(claim["unique_credit_total"], 0.26)
        self.assertEqual(claim["shared_pool"], 0.72)
        self.assertAlmostEqual(
            claim["unique_credit_total"] + claim["shared_pool"],
            claim["score"], places=4)
        self.assertTrue(claim["shared_pool_dominant"])
        self.assertGreater(claim["shared_pool_share"], 0.5)

    def test_lone_sense_pool_zero(self):
        self.assertEqual(unique_sense_credit({"vision": 0.9}),
                         {"vision": 0.9})

    def test_dummy_and_beside_certain_prove_nothing(self):
        credit = unique_sense_credit(
            {"a": 1.0, "b": 0.9, "c": 0.0})
        self.assertEqual(credit, {"a": 0.1, "b": 0.0, "c": 0.0})

    def test_weak_second_sense_pool_not_dominant(self):
        # Vision 0.5 + ocr 0.5: score 0.75, unique 0.25 each,
        # pool 0.25 = 1/3 of score -- mostly unique proof.
        claim = fuse(seen(0.5, 0.5),
                     sense_credit=True)["corroboration"][0]
        self.assertEqual(claim["unique_credit"],
                         {"ocr": 0.25, "vision": 0.25})
        self.assertEqual(claim["shared_pool"], 0.25)
        self.assertFalse(claim["shared_pool_dominant"])

    def test_unique_never_exceeds_shapley_share_story(self):
        # Equal strong senses: Shapley 0.495 each (fair split),
        # unique only 0.09 each -- the gap IS the shared pool.
        self.assertEqual(
            unique_sense_credit({"a": 0.9, "b": 0.9}),
            {"a": 0.09, "b": 0.09})

    def test_invalid_inputs_raise(self):
        for bad in ({}, {"a": 1.5}, {"a": True}, {"a": "x"}, []):
            with self.assertRaises(ValueError):
                unique_sense_credit(bad)

    def test_tool_wiring(self):
        out = dispatch("senses_fuse", {
            "events": [e.to_dict() for e in seen()],
            "sense_credit": True})
        claim = out["corroboration"][0]
        self.assertEqual(claim["shared_pool"], 0.72)
        self.assertEqual(claim["unique_credit"]["vision"], 0.18)


if __name__ == "__main__":
    unittest.main()
