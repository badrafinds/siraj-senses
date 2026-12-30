"""Registry handshake rehearsal: draft manifest locked, indexer
handshake proven, nothing claimed published."""
import json
import pathlib
import shutil
import tempfile
import unittest

from siraj_senses.handshake import (rehearse_registry_handshake,
                                    validate_server_json)

ROOT = pathlib.Path(__file__).resolve().parent.parent


class ValidateServerJson(unittest.TestCase):
    def test_draft_manifest_matches_package(self):
        report = validate_server_json(ROOT)
        self.assertEqual(report["errors"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["published"])

    def _mutated(self, mutate):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for name in ("server.json", "pyproject.toml", "README.md"):
            shutil.copy(ROOT / name, tmp / name)
        manifest = json.loads((tmp / "server.json").read_text())
        mutate(manifest, tmp)
        (tmp / "server.json").write_text(json.dumps(manifest))
        return validate_server_json(tmp)

    def test_version_drift_fails(self):
        report = self._mutated(
            lambda m, tmp: m.update(version="9.9.9"))
        self.assertFalse(report["ok"])
        self.assertTrue(any("version" in e for e in report["errors"]))

    def test_long_description_fails(self):
        report = self._mutated(
            lambda m, tmp: m.update(description="x" * 101))
        self.assertFalse(report["ok"])
        self.assertTrue(any("100" in e for e in report["errors"]))

    def test_missing_mcp_argument_fails(self):
        def drop(m, tmp):
            m["packages"][0]["packageArguments"] = []
        report = self._mutated(drop)
        self.assertFalse(report["ok"])
        self.assertTrue(any("mcp" in e for e in report["errors"]))

    def test_missing_readme_marker_fails(self):
        def strip(m, tmp):
            readme = (tmp / "README.md").read_text()
            (tmp / "README.md").write_text(
                readme.replace("mcp-name:", "mcp_name:"))
        report = self._mutated(strip)
        self.assertFalse(report["ok"])
        self.assertTrue(any("marker" in e for e in report["errors"]))

    def test_missing_manifest_reported_not_raised(self):
        report = validate_server_json(
            pathlib.Path(tempfile.mkdtemp()))
        self.assertFalse(report["ok"])
        self.assertTrue(report["errors"])


class HandshakeRehearsal(unittest.TestCase):
    def test_indexer_handshake_against_real_server(self):
        report = rehearse_registry_handshake(ROOT)
        self.assertEqual(report["errors"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["published"])
        self.assertEqual(report["protocolVersion"], "2025-03-26")
        self.assertGreaterEqual(report["tools"], 40)


if __name__ == "__main__":
    unittest.main()
