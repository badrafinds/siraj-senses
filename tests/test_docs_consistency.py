"""Docs consistency guards: the front door must not drift from the repo.

Maintenance 2026-12-27 found examples 21-24 shipped but unlisted in the
README. These tests make that class of staleness fail CI instead of
waiting for a human audit: every example is linked from the README,
every internal markdown link resolves, and the version strings agree.
"""
import ast
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]
                       / "src"))

ROOT = pathlib.Path(__file__).resolve().parents[1]


class DocsConsistency(unittest.TestCase):
    def test_every_example_is_linked_from_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        examples = sorted(p.name for p in (ROOT / "examples").glob("*.py"))
        self.assertTrue(examples, "no examples found -- wrong repo root?")
        missing = [name for name in examples
                   if f"(examples/{name})" not in readme]
        self.assertEqual([], missing,
                         f"examples not linked from README: {missing}")

    def test_internal_markdown_links_resolve(self):
        # Maintenance 2027-01-01: the link guard covered only
        # README + docs/, so a broken link in CONTRIBUTING,
        # SECURITY, SUPPORT, ROADMAP, CHANGELOG or the examples
        # index would ship unnoticed -- exactly the files a
        # first-time contributor or reporter follows. Cover
        # every markdown file a stranger can land on.
        broken = []
        markdown = [*sorted(ROOT.glob("*.md")),
                    *sorted((ROOT / "docs").glob("*.md")),
                    ROOT / "examples" / "README.md"]
        for md in markdown:
            for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)",
                                     md.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                if not (md.parent / target).exists():
                    broken.append(f"{md.relative_to(ROOT)} -> {target}")
        self.assertEqual([], broken, f"broken internal links: {broken}")

    def test_every_cli_subcommand_is_in_readme(self):
        # Maintenance 2026-12-28: audio/video/archive/document/turn/
        # readback/check-id/reconcile/fuse/serve shipped but were absent
        # from the README CLI block. Guard the whole surface, with a
        # word boundary so "cli tools" cannot cover "cli tool".
        cli = (ROOT / "src" / "siraj_senses" / "cli.py").read_text(
            encoding="utf-8")
        commands = re.findall(r'(?m)^\s*\w+ = sub\.add_parser\("([^"]+)"'
                              r'|^\s*sub\.add_parser\("([^"]+)"', cli)
        names = sorted({a or b for a, b in commands})
        self.assertTrue(names, "no CLI subcommands found -- wrong root?")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        missing = [name for name in names
                   if not re.search(rf"cli {re.escape(name)}(?![\w-])",
                                    readme)]
        self.assertEqual([], missing,
                         f"CLI subcommands not in README: {missing}")

    def test_every_example_is_in_examples_readme(self):
        index = (ROOT / "examples" / "README.md").read_text(
            encoding="utf-8")
        examples = sorted(p.name for p in (ROOT / "examples").glob("*.py"))
        missing = [name for name in examples
                   if f"({name})" not in index]
        self.assertEqual([], missing,
                         f"examples not in examples/README: {missing}")

    def test_version_strings_agree(self):
        init = (ROOT / "src" / "siraj_senses" / "__init__.py").read_text(
            encoding="utf-8")
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        init_version = re.search(r'__version__\s*=\s*"([^"]+)"', init)
        project_version = re.search(r'(?m)^version\s*=\s*"([^"]+)"',
                                    pyproject)
        self.assertIsNotNone(init_version, "__version__ not found")
        self.assertIsNotNone(project_version, "pyproject version not found")
        self.assertEqual(init_version.group(1), project_version.group(1))
        # Maintenance 2026-12-29: CITATION.cff still said 0.10.0
        # after the 0.11.0 bump, so citations pointed at the
        # wrong release. Guard it with the other two strings.
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        citation_version = re.search(r'(?m)^version:\s*"([^"]+)"',
                                     citation)
        self.assertIsNotNone(citation_version,
                             "CITATION.cff version not found")
        self.assertEqual(init_version.group(1),
                         citation_version.group(1),
                         "CITATION.cff version is stale")

    def test_server_json_versions_agree(self):
        # Maintenance 2026-12-30: server.json (the MCP Registry
        # draft) carries the version twice -- top level and
        # inside packages[0] -- and neither was guarded, so a
        # bump could publish a registry entry pointing at a
        # release that does not exist. Guard both, plus the
        # identity fields the registry keys on.
        import json
        server = json.loads(
            (ROOT / "server.json").read_text(encoding="utf-8"))
        init = (ROOT / "src" / "siraj_senses" / "__init__.py").read_text(
            encoding="utf-8")
        version = re.search(r'__version__\s*=\s*"([^"]+)"',
                            init).group(1)
        self.assertEqual(version, server["version"],
                         "server.json version is stale")
        self.assertEqual(1, len(server["packages"]))
        pkg = server["packages"][0]
        if pkg.get("registryType") == "oci":
            self.assertTrue(
                pkg["identifier"].endswith(":" + version),
                "server.json OCI tag is stale")
        else:
            self.assertEqual(version, pkg["version"],
                             "server.json package version is stale")
        self.assertEqual("io.github.badrafinds/siraj-senses",
                         server["name"])
        self.assertEqual(
            "https://github.com/badrafinds/siraj-senses",
            server["repository"]["url"])

    def test_readme_headline_counts_match_reality(self):
        # Maintenance 2026-12-28: the README headline counts are
        # the first numbers a stranger checks; guard all three
        # against the repo instead of trusting each ship to
        # update them by hand. Test count = AST count of test_
        # methods (matches unittest discovery; no imports, so
        # optional-dependency skips cannot skew it).
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        # Maintenance 2026-12-31: the guard used re.search, so
        # only the first (headline) claim was checked while the
        # README footer repeated the counts and drifted to
        # 1099 tests / 113 examples unnoticed. Check every
        # claim in the file, not just the first.
        claims = re.findall(r"(\d+) tests, (\d+) MCP tools, "
                            r"(\d+) examples\.", readme)
        self.assertTrue(claims, "README headline counts not found")
        claimed = {(int(t), int(n), int(e)) for t, n, e in claims}
        self.assertEqual(1, len(claimed),
                         f"README count claims disagree: {claimed}")
        claimed_tests, claimed_tools, claimed_examples = (
            claimed.pop())
        actual_tests = 0
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            actual_tests += sum(
                1 for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef,
                                     ast.AsyncFunctionDef))
                and node.name.startswith("test_"))
        from siraj_senses import tool_schemas
        self.assertEqual(claimed_tests, actual_tests,
                         "README test count is stale")
        self.assertEqual(claimed_tools, len(tool_schemas()),
                         "README MCP tool count is stale")
        self.assertEqual(
            claimed_examples,
            len(list((ROOT / "examples").glob("*.py"))),
            "README example count is stale")

    def test_roadmap_does_not_list_shipped_mirrors_as_todo(self):
        # Maintenance 2026-12-29: ROADMAP still called the PE
        # mirror the "next container" after examples 51 (PE) and
        # 52 (Mach-O) had shipped. An unchecked roadmap entry
        # naming a format that already has a *_mirror example is
        # stale by construction; fail CI instead of drifting.
        roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        unchecked = re.findall(r"(?ms)^- \[ \] .*?(?=^- \[|\Z)",
                               roadmap)
        labels = {"macho": "Mach-O", "sevenzip": "7z",
                  "sqlite": "SQLite"}
        stale = []
        for path in sorted((ROOT / "examples").glob("*_mirror.py")):
            slug = re.sub(r"^\d+_|_mirror$", "", path.stem)
            label = labels.get(slug, slug.upper())
            for entry in unchecked:
                if re.search(rf"(?<![\w-]){re.escape(label)}"
                             rf"(?![\w-])", entry):
                    stale.append(f"{path.name}: {entry.splitlines()[0]}")
        self.assertEqual([], stale,
                         f"roadmap lists shipped mirrors as todo: "
                         f"{stale}")

    def test_ci_python_matrix_has_matching_classifiers(self):
        # Maintenance 2026-12-29: CI proved Python 3.13 while
        # pyproject classifiers stopped at 3.12, so the PyPI
        # page would undersell a version CI actually covers.
        # Every matrix version needs its classifier, and every
        # classifier version needs a matrix leg proving it.
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8")
        matrix = re.search(r"python-version:\s*\[([^\]]+)\]", ci)
        self.assertIsNotNone(matrix, "CI python matrix not found")
        ci_versions = set(re.findall(r'"(\d+\.\d+)"', matrix.group(1)))
        self.assertTrue(ci_versions, "CI python matrix is empty")
        pyproject = (ROOT / "pyproject.toml").read_text(
            encoding="utf-8")
        classifier_versions = set(re.findall(
            r'"Programming Language :: Python :: (\d+\.\d+)"',
            pyproject))
        self.assertEqual(ci_versions, classifier_versions,
                         "CI matrix and pyproject Python "
                         "classifiers disagree")

    def test_py_typed_marker_is_shipped(self):
        # Maintenance 2026-12-29: typed consumers only honour
        # inline annotations when py.typed is inside the
        # installed package; the marker must exist and be
        # declared as package data or the wheel drops it.
        self.assertTrue(
            (ROOT / "src" / "siraj_senses" / "py.typed").exists(),
            "src/siraj_senses/py.typed missing")
        pyproject = (ROOT / "pyproject.toml").read_text(
            encoding="utf-8")
        self.assertIn("[tool.setuptools.package-data]", pyproject)
        self.assertRegex(
            pyproject,
            r'(?m)^siraj_senses\s*=\s*\[\s*"py\.typed"\s*\]')
        self.assertIn('"Typing :: Typed"', pyproject)

    # First-screen gate (run #83, spec run #82): strangers
    # judge a repo in the first screen, so the funnel is a
    # tested surface like the code. Docs-as-code CI usually
    # lints prose/structure (Vale, markdownlint); this guards
    # the part those tools cannot see -- proof and limits
    # above the first runnable command, with no dependency.
    def _readme_lines(self):
        return (ROOT / "README.md").read_text(
            encoding="utf-8").splitlines()

    def test_first_screen_has_hero_and_promise(self):
        lines = self._readme_lines()
        head = "\n".join(lines[:6])
        self.assertIn("![", head, "hero image left first screen")
        self.assertRegex(head, r"(?m)^\*\*.+\*\*$",
                         "one-line promise left first screen")

    def test_proof_table_above_quickstart_with_checks(self):
        lines = self._readme_lines()
        proof = next(i for i, l in enumerate(lines)
                     if l.startswith("## Check it in a minute"))
        quick = next(i for i, l in enumerate(lines)
                     if "quickstart" in l and l.startswith("## "))
        self.assertLess(proof, quick)
        rows = [l for l in lines[proof:quick]
                if l.startswith("|") and "---" not in l
                and "Claim" not in l]
        self.assertGreaterEqual(len(rows), 4,
                                "proof table shrank")
        for row in rows:
            self.assertTrue("`" in row or "](" in row,
                            f"proof row has no check: {row}")

    def test_headline_counts_in_first_screen(self):
        head = "\n".join(self._readme_lines()[:30])
        self.assertRegex(
            head, r"\d+ tests, \d+ MCP tools, \d+ examples\.",
            "proof numbers left the first screen")

    def test_cannot_do_block_above_quickstart(self):
        lines = self._readme_lines()
        cannot = next(i for i, l in enumerate(lines)
                      if l.startswith("What it cannot do yet"))
        quick = next(i for i, l in enumerate(lines)
                     if "quickstart" in l and l.startswith("## "))
        self.assertLess(cannot, quick)
        self.assertIn("PyPI", "\n".join(lines[cannot:quick]),
                      "cannot-do block stopped naming PyPI gap")

    def test_first_runnable_command_stays_high(self):
        lines = self._readme_lines()
        fence = next(i for i, l in enumerate(lines)
                     if l.startswith("```bash"))
        # 0-based 36 today (line 37); allow small drift only,
        # so daily ships cannot bury the door under prose.
        self.assertLessEqual(fence, 40,
                             "first bash block sank below line 41")
        self.assertIn("cli demo", "\n".join(lines[fence:fence + 8]),
                      "quickstart no longer runs the demo")

    def test_readme_free_of_hype_words(self):
        # Vendored slop subset (run #82 gate): hype words
        # that survived nowhere in the cleaned README must
        # not creep back in with the next feature ship.
        readme = (ROOT / "README.md").read_text(
            encoding="utf-8").lower()
        banned = ["synergy", "seamless", "revolutionize",
                  "game-changer", "game changer",
                  "cutting-edge", "delve", "supercharge",
                  "world-class", "best-in-class"]
        found = [w for w in banned if w in readme]
        self.assertEqual([], found,
                         f"hype words back in README: {found}")

    def test_security_policy_routes_reports_privately(self):
        # Maintenance 2026-12-31: SUPPORT.md said "do not open a
        # public issue, follow SECURITY.md" while SECURITY.md
        # itself said "report via GitHub issues" -- even though
        # private vulnerability reporting is enabled on the
        # repo. A reporter following either file could disclose
        # a flaw publicly. Guard the private route in both.
        security = (ROOT / "SECURITY.md").read_text(
            encoding="utf-8")
        self.assertIn(
            "https://github.com/badrafinds/siraj-senses/"
            "security/advisories/new", security,
            "SECURITY.md lost the private reporting route")
        self.assertNotIn("Report issues via GitHub issues",
                         security)
        support = (ROOT / "SUPPORT.md").read_text(encoding="utf-8")
        self.assertIn("do not open a public issue",
                      support.lower())

    def test_security_supported_version_matches_current(self):
        # Maintenance 2027-01-01: SECURITY.md still listed
        # 0.12.x as the supported line after the 0.13.0 bump,
        # so a reporter on the current release could read
        # themselves as unsupported. Guard the table against
        # __version__ like CITATION.cff / server.json.
        init = (ROOT / "src" / "siraj_senses" / "__init__.py").read_text(
            encoding="utf-8")
        version = re.search(r'__version__\s*=\s*"(\d+)\.(\d+)\.',
                            init)
        self.assertIsNotNone(version, "__version__ not found")
        line = f"{version.group(1)}.{version.group(2)}.x"
        security = (ROOT / "SECURITY.md").read_text(
            encoding="utf-8")
        self.assertIn(f"| {line} / `main` | Yes |", security,
                      "SECURITY.md supported-version table is stale")

    def test_tool_names_are_unique(self):
        # A duplicated tool name would silently shadow the
        # earlier schema for MCP clients; fail CI instead.
        from siraj_senses import tool_schemas
        names = [t["name"] for t in tool_schemas()]
        self.assertEqual(len(names), len(set(names)),
                         f"duplicate tool names: {names}")


if __name__ == "__main__":
    unittest.main()
