"""Example 02 must degrade honestly without the [documents] extra.

Maintenance 2026-12-27: read_document() gained a degradation mirror
(facts + missing_senses, no "markdown" key, no "error"), but example
02 still indexed out["markdown"] unconditionally and crashed with a
raw KeyError when MarkItDown was missing -- exactly the fake-failure
mode the mirror exists to prevent. CI never saw it: the zero-dep job
excluded 02 and the documents job has MarkItDown installed.

This test runs the example as a stranger would and accepts either
honest outcome: full round-trip (extra installed) or facts + named
install hint (extra missing). A traceback is never acceptable.
"""
import os
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Example02Degrades(unittest.TestCase):
    def test_example_02_never_crashes(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        proc = subprocess.run(
            [sys.executable, str(ROOT / "examples" / "02_read_and_replay.py")],
            capture_output=True, text=True, timeout=60, env=env, cwd=ROOT)
        self.assertNotIn("Traceback", proc.stderr, proc.stderr)
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        honest = ("OK: read -> journal -> replay round-trip" in proc.stdout
                  or "missing sense: markitdown" in proc.stdout)
        self.assertTrue(honest, proc.stdout)


if __name__ == "__main__":
    unittest.main()
