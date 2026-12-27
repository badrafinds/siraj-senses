import contextlib, io, json, os, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.voices import (classify_license, discover_voices,
                                 inspect_voice, check_voice, LicenseError)
from siraj_senses.tools import dispatch
from siraj_senses.cli import main as cli_main

def _voice(root, rel, card=None, config=True):
    """Real on-disk Piper layout: .onnx + .onnx.json + MODEL_CARD."""
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pathlib.Path(path).write_bytes(b"\x08\x01fake-onnx-weights")
    if config:
        pathlib.Path(path + ".json").write_text(json.dumps(
            {"audio": {"sample_rate": 22050}, "num_speakers": 1,
             "language": {"code": "en_US"}}))
    if card is not None:
        pathlib.Path(os.path.join(os.path.dirname(path),
                                  "MODEL_CARD")).write_text(card)
    return path

class Classify(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(classify_license("License: CC0")[1], True)
        self.assertEqual(classify_license("CC-BY-NC-SA 4.0")[1], False)
        self.assertEqual(classify_license(
            "Commercial synthesis is not allowed.")[1], False)
        self.assertEqual(classify_license("A nice voice.")[1], None)
    def test_nc_wins_over_permissive_mention(self):
        # Conservative: a card citing both is treated as non-commercial.
        card = "Dataset: CC-BY. Voice: non-commercial use only."
        self.assertEqual(classify_license(card)[1], False)

class Discover(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        _voice(self.dir, "en/en_US/amy/medium/en_US-amy-medium.onnx",
               card="License: CC0 (public domain)")
        self.nc = _voice(self.dir, "en/en_US/lessac/medium/en_US-lessac-medium.onnx",
               card="Derived from the lessac dataset.\n"
                    "Commercial use of synthesized speech is excluded.")
        self.bare = _voice(self.dir, "fr/fr_FR/siwis/low/fr_FR-siwis-low.onnx")
    def test_discovery_and_metadata(self):
        voices = {v.name: v for v in discover_voices([self.dir])}
        self.assertEqual(len(voices), 3)
        amy = voices["en_US-amy-medium"]
        self.assertEqual((amy.language, amy.sample_rate, amy.commercial),
                         ("en_US", 22050, True))
        self.assertEqual(voices["en_US-lessac-medium"].commercial, False)
        self.assertIsNone(voices["fr_FR-siwis-low"].commercial)  # no card
    def test_commercial_gate(self):
        self.assertTrue(check_voice(self.nc, commercial=False)["allowed"])
        with self.assertRaises(LicenseError):
            check_voice(self.nc, commercial=True)
        with self.assertRaises(LicenseError):   # unknown != allowed
            check_voice(self.bare, commercial=True)
        self.assertIn("unknown", check_voice(self.bare)["warning"])
    def test_missing_voice(self):
        with self.assertRaises(FileNotFoundError):
            inspect_voice(os.path.join(self.dir, "nope.onnx"))

class Wiring(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.nc = _voice(self.dir, "v/en_US-lessac-medium.onnx",
                         card="Non-commercial use only.")
    def test_tool_lists_voices(self):
        r = dispatch("senses_voices", {"dirs": [self.dir]})
        self.assertEqual(r["voices"][0]["commercial"], False)
    def test_speak_refused_before_piper_loads(self):
        # license_checked claimed true, commercial NC voice: still refused,
        # and refused by the card — Piper is not even installed here.
        r = dispatch("senses_speak",
                     {"text": "buy now", "voice_path": self.nc,
                      "out_wav": os.path.join(self.dir, "o.wav"),
                      "license_checked": True, "commercial": True})
        self.assertEqual(r["error"], "license_refused")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "o.wav")))
    def test_cli_voices(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli_main(["voices", self.dir])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("en_US-lessac-medium", out)
        self.assertIn("NON-COMMERCIAL", out)

if __name__ == "__main__":
    unittest.main()
