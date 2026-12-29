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
        broken = []
        for md in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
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

    def test_readme_headline_counts_match_reality(self):
        # Maintenance 2026-12-28: the README headline counts are
        # the first numbers a stranger checks; guard all three
        # against the repo instead of trusting each ship to
        # update them by hand. Test count = AST count of test_
        # methods (matches unittest discovery; no imports, so
        # optional-dependency skips cannot skew it).
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        m = re.search(r"(\d+) tests, (\d+) MCP tools, "
                      r"(\d+) examples\.", readme)
        self.assertIsNotNone(m, "README headline counts not found")
        claimed_tests, claimed_tools, claimed_examples = (
            int(g) for g in m.groups())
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

    def test_tool_names_are_unique(self):
        # A duplicated tool name would silently shadow the
        # earlier schema for MCP clients; fail CI instead.
        from siraj_senses import tool_schemas
        names = [t["name"] for t in tool_schemas()]
        self.assertEqual(len(names), len(set(names)),
                         f"duplicate tool names: {names}")


if __name__ == "__main__":
    unittest.main()
