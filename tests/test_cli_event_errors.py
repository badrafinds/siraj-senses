"""CLI event-file errors: JSON error + hint, never a traceback.

Maintenance 2026-12-29: `fuse` and `journal record` dumped a raw
traceback on a missing file or invalid JSON, while readback /
reconcile / tool already returned {"error": ..., "hint": ...}
with exit 1. Guard the fixed behaviour for both commands.
"""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses.cli import main as cli_main


def run_cli(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = cli_main(argv)
    return rc, json.loads(out.getvalue())


class CliEventErrors(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_fuse_missing_file_is_json_error(self):
        rc, out = run_cli(["fuse", str(self.dir / "nope.json")])
        self.assertEqual(1, rc)
        self.assertEqual("bad_events", out["error"])
        self.assertIn("nope.json", out["hint"])

    def test_fuse_invalid_json_is_json_error(self):
        rc, out = run_cli(["fuse", self.write("bad.json", "not json")])
        self.assertEqual(1, rc)
        self.assertEqual("bad_events", out["error"])

    def test_fuse_non_list_is_json_error(self):
        rc, out = run_cli(["fuse", self.write("obj.json", '{"a": 1}')])
        self.assertEqual(1, rc)
        self.assertEqual("bad_events", out["error"])
        self.assertIn("JSON list", out["hint"])

    def test_fuse_malformed_event_is_json_error(self):
        bad = json.dumps([{"modality": "vision"}])  # no label
        rc, out = run_cli(["fuse", self.write("ev.json", bad)])
        self.assertEqual(1, rc)
        self.assertEqual("bad_events", out["error"])

    def test_journal_record_invalid_json_is_json_error(self):
        db = str(self.dir / "j.db")
        rc, out = run_cli(["journal", "record",
                           self.write("bad.json", "not json"),
                           "--db", db])
        self.assertEqual(1, rc)
        self.assertEqual("bad_events", out["error"])

    def test_fuse_valid_events_still_fuse(self):
        good = json.dumps([{"modality": "ocr", "label": "text",
                            "confidence": 0.9, "text": "Total 10"}])
        rc, out = run_cli(["fuse", self.write("ok.json", good)])
        self.assertEqual(0, rc)
        self.assertIn("events", out)


if __name__ == "__main__":
    unittest.main()
