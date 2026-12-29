"""Missing-sense ignorance mass: an absent expected sense caps
corroboration instead of survivors renormalising to full."""
import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import Modality, SenseEvent, fuse
from siraj_senses.tools import dispatch


def ev(modality, label, conf, **kw):
    return SenseEvent(modality, label, conf, **kw)


def seen():
    return [ev(Modality.VISION, "invoice", 0.9, bbox=(0, 0, 1, 1)),
            ev(Modality.OCR, "text", 0.8, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8))]


class MissingSenseIgnorance(unittest.TestCase):
    def test_default_caps_nothing(self):
        out = fuse(seen())
        self.assertEqual(out["corroboration"][0]["score"], 0.98)
        self.assertNotIn("uncapped_score", out["corroboration"][0])
        self.assertEqual(out["missing_senses"]["ignorance_mass"], 0.0)
        self.assertEqual(out["summary"]["missing_modalities"], [])

    def test_missing_sense_caps_at_one_minus_ignorance(self):
        out = fuse(seen(), expected_modalities={
            "vision": 0.4, "ocr": 0.4, "speech": 0.2})
        claim = out["corroboration"][0]
        self.assertEqual(claim["uncapped_score"], 0.98)
        self.assertEqual(claim["score"], 0.8)  # cap 1 - 0.2
        self.assertEqual(claim["missing_modalities"], ["speech"])
        self.assertEqual(out["missing_senses"]["score_cap"], 0.8)
        self.assertEqual(out["summary"]["ignorance_mass"], 0.2)

    def test_all_expected_present_no_cap(self):
        out = fuse(seen(), expected_modalities=["vision", "ocr"])
        self.assertEqual(out["corroboration"][0]["score"], 0.98)
        self.assertEqual(out["missing_senses"]["missing"], [])

    def test_list_form_equal_shares(self):
        out = fuse(seen(), expected_modalities=[
            "vision", "ocr", "speech", "text"])
        self.assertEqual(out["missing_senses"]["ignorance_mass"], 0.5)
        self.assertEqual(out["corroboration"][0]["score"], 0.5)

    def test_below_min_confidence_counts_missing(self):
        events = seen() + [ev(Modality.SPEECH, "s", 0.1,
                              text="Total: 4,900 DZD")]
        out = fuse(events, expected_modalities={
            "vision": 0.4, "ocr": 0.4, "speech": 0.2})
        self.assertEqual(out["missing_senses"]["missing"], ["speech"])

    def test_cap_can_move_routing_off_accept(self):
        plain = fuse(seen(), stakes="normal")
        capped = fuse(seen(), stakes="normal",
                      expected_modalities={"vision": 0.3, "ocr": 0.3,
                                           "speech": 0.4})
        self.assertEqual(plain["routing"][0]["decision"], "accept")
        self.assertNotEqual(capped["routing"][0]["decision"], "accept")

    def test_invalid_declarations_raise(self):
        for bad in ({"smell": 0.5}, {"vision": True}, {"vision": 0},
                    {"vision": 1.5}, {"vision": "0.5"}, {}, [],
                    "vision", 42):
            with self.assertRaises(ValueError, msg=repr(bad)):
                fuse(seen(), expected_modalities=bad)

    def test_tool_wiring(self):
        out = dispatch("senses_fuse", {
            "events": [e.to_dict() for e in seen()],
            "expected_modalities": {"vision": 0.4, "ocr": 0.4,
                                    "speech": 0.2}})
        self.assertEqual(out["corroboration"][0]["score"], 0.8)
        bad = dispatch("senses_fuse", {
            "events": [], "expected_modalities": {"smell": 1}})
        self.assertEqual(bad["error"], "bad_expected_modalities")


if __name__ == "__main__":
    unittest.main()
