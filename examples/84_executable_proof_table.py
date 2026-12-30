"""Executable proof table: README claims CI actually runs.

The proof table at the top of the README pairs each claim with a
check command. verify_proof_table extracts those commands,
classifies each against a fixed allowlist (demo/doctor/tools run
now with no shell; the unittest command is the suite itself, so
it is reported as suite-verified, never as executed; anything
else is rejected), runs the runnable ones, and fails if a command
exits non-zero or the tools count contradicts its row.
Zero deps:
  python3 examples/84_executable_proof_table.py
"""
import pathlib, sys
ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))
from siraj_senses.proof import verify_proof_table

report = verify_proof_table(
    (ROOT / "README.md").read_text(encoding="utf-8"), ROOT)
for entry in report["entries"]:
    state = (f"exit {entry['exit_code']}" if entry["executed"]
             else entry["kind"])
    print(f"{state:>8}  {entry['command']}")
print("proof table ok:", report["ok"])
