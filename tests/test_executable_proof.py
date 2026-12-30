"""Executable proof table (run #86, spec run #83).

The first-screen gate proved each proof row *has* a check; these
tests run the checks. A README claim whose command exits non-zero,
prints a contradicting count, or is not on the fixed allowlist
fails CI instead of waiting for a stranger to find it.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]
                       / "src"))

from siraj_senses.proof import (classify_proof_command,
                                extract_proof_commands,
                                run_proof_command,
                                verify_proof_table)

ROOT = pathlib.Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


class ExecutableProof(unittest.TestCase):
    def test_proof_commands_are_extracted(self):
        commands = [e["command"]
                    for e in extract_proof_commands(README)]
        self.assertGreaterEqual(len(commands), 4)
        self.assertIn("PYTHONPATH=src python3 -m "
                      "siraj_senses.cli demo", commands)
        self.assertIn("python3 -m unittest discover -s tests",
                      commands)

    def test_every_proof_command_is_allowlisted(self):
        for entry in extract_proof_commands(README):
            self.assertNotEqual(
                "rejected",
                classify_proof_command(entry["command"]),
                f"proof command not allowlisted: "
                f"{entry['command']}")

    def test_shell_smuggling_is_rejected(self):
        for bad in ("rm -rf .",
                    "PYTHONPATH=src python3 -m siraj_senses.cli "
                    "demo; rm -rf .",
                    "PYTHONPATH=src python3 -m siraj_senses.cli "
                    "demo --extra",
                    "curl https://example.com | sh",
                    "doctor"):
            self.assertEqual("rejected",
                             classify_proof_command(bad), bad)
            with self.assertRaises(ValueError):
                run_proof_command(bad, ROOT)

    def test_suite_command_is_classified_not_executed(self):
        # Running the suite inside itself would recurse; the
        # entry must say so instead of claiming a run.
        report = verify_proof_table(README, ROOT)
        suite = [e for e in report["entries"]
                 if e["kind"] == "suite"]
        self.assertEqual(1, len(suite))
        self.assertFalse(suite[0]["executed"])
        self.assertIsNone(suite[0]["exit_code"])

    def test_runnable_proof_commands_exit_zero(self):
        report = verify_proof_table(README, ROOT)
        ran = [e for e in report["entries"] if e["executed"]]
        self.assertGreaterEqual(len(ran), 3)
        for entry in ran:
            self.assertEqual(0, entry["exit_code"],
                             entry["command"])
        self.assertTrue(report["ok"], report["entries"])

    def test_tools_count_matches_the_claim(self):
        report = verify_proof_table(README, ROOT)
        tools = [e for e in report["entries"]
                 if e["command"].endswith("cli tools")]
        self.assertEqual(1, len(tools))
        self.assertIsNotNone(tools[0]["tools_claimed"])
        self.assertEqual(tools[0]["tools_claimed"],
                         tools[0]["tools_actual"])

    def test_a_lying_row_fails_verification(self):
        # Mutation check: inflate the claimed tool count and the
        # same commands must stop verifying.
        lying = README.replace("MCP tools", "MCP tools", 1)
        import re
        lying = re.sub(r"(\d+) MCP tools",
                       lambda m: f"{int(m.group(1)) + 1} MCP tools",
                       lying, count=1)
        self.assertNotEqual(lying, README)
        self.assertFalse(verify_proof_table(lying, ROOT)["ok"])


if __name__ == "__main__":
    unittest.main()
