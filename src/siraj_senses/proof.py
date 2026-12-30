"""Executable proof table: README claims CI actually runs.

Run #83 made the first screen a tested surface (proof above the
quickstart, a check in every row). That still only proved a check
*exists*. Executable-docs tools (doctest for Markdown, mdproof)
close the next gap by running the documented commands, but each
is a new dependency and none knows which of our commands are safe
to run unattended. This module is the narrow version: extract the
backticked commands from the proof table, classify each against a
fixed allowlist, and run the safe ones with no shell.

Safety contract: a proof command is never executed through a
shell, never with caller-supplied arguments, and only in these
exact shapes:

- ``PYTHONPATH=src python3 -m siraj_senses.cli demo|doctor|tools``
  -> run now, exit code (and, for ``tools``, the tool count
  against the claimed count) must agree with the row.
- ``python3 -m unittest discover -s tests`` -> ``suite``: this
  command *is* the test suite, so running it inside itself would
  recurse. It is verified by the suite executing this code plus
  the headline-count guard, and reported as such, never as run.
- anything else (shell metacharacters, other programs, extra
  flags) -> ``rejected``. A proof row that wants a new command
  must extend the allowlist in review, not smuggle it in prose.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

_RUN_RE = re.compile(
    r"^PYTHONPATH=src python3 -m siraj_senses\.cli "
    r"(demo|doctor|tools)$")
_SUITE_CMD = "python3 -m unittest discover -s tests"
_SHELL_META = set(";&|<>$`\\\"'\n")


def extract_proof_commands(readme_text):
    """Backticked commands in the proof table, with their claim.

    Only rows between the ``## Check it in a minute`` heading and
    the next ``## `` heading count; commands elsewhere in the
    README are documentation, not proof claims.
    """
    lines = readme_text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines)
                     if line.startswith("## Check it in a minute"))
    except StopIteration:
        return []
    found = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or cells[0] == "Claim":
            continue
        for command in re.findall(r"`([^`]+)`", cells[1]):
            found.append({"claim": cells[0], "command": command})
    return found


def classify_proof_command(command):
    """``run`` / ``suite`` / ``rejected`` for one proof command."""
    if any(ch in _SHELL_META for ch in command):
        return "rejected"
    if _RUN_RE.match(command):
        return "run"
    if command == _SUITE_CMD:
        return "suite"
    return "rejected"


def run_proof_command(command, root, timeout=60):
    """Run one allowlisted command, no shell, from the repo root.

    ``python3`` is translated to the running interpreter so CI
    proves the command on the Python it is testing, and
    ``PYTHONPATH=src`` is applied as an environment entry, not
    parsed by a shell. Raises ValueError for anything not
    classified ``run`` -- callers cannot widen the allowlist by
    passing a string through.
    """
    match = _RUN_RE.match(command)
    if not match or classify_proof_command(command) != "run":
        raise ValueError(f"not an allowlisted proof command: "
                         f"{command!r}")
    root = pathlib.Path(root)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "siraj_senses.cli", match.group(1)],
        cwd=root, env=env, capture_output=True, text=True,
        timeout=timeout)
    return {"command": command, "subcommand": match.group(1),
            "exit_code": proc.returncode, "stdout": proc.stdout,
            "stderr": proc.stderr}


def verify_proof_table(readme_text, root, timeout=60):
    """Run every runnable proof command; report, never fake.

    Returns one entry per extracted command with its class and,
    for run-class commands, the real exit code. ``ok`` is False
    if any command is rejected, exits non-zero, or (for the
    ``tools`` command) prints a tool count contradicting the
    ``N MCP tools`` claim in its own row. Suite-class entries
    carry ``executed: False`` so a report cannot dress the
    recursion guard up as a run.
    """
    entries = []
    ok = True
    for item in extract_proof_commands(readme_text):
        kind = classify_proof_command(item["command"])
        entry = {**item, "kind": kind, "executed": False,
                 "exit_code": None}
        if kind == "rejected":
            ok = False
        elif kind == "run":
            result = run_proof_command(item["command"], root,
                                       timeout=timeout)
            entry["executed"] = True
            entry["exit_code"] = result["exit_code"]
            if result["exit_code"] != 0:
                ok = False
            if result["subcommand"] == "tools":
                claimed = re.search(r"(\d+) MCP tools",
                                    item["claim"])
                try:
                    actual = len(json.loads(
                        result["stdout"])["tools"])
                except (ValueError, KeyError, TypeError):
                    actual = None
                entry["tools_claimed"] = (int(claimed.group(1))
                                          if claimed else None)
                entry["tools_actual"] = actual
                if actual is None or (
                        claimed
                        and actual != int(claimed.group(1))):
                    ok = False
        entries.append(entry)
    return {"ok": ok, "entries": entries}
