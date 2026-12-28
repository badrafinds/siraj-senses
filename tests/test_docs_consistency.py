"""Docs consistency guards: the front door must not drift from the repo.

Maintenance 2026-12-27 found examples 21-24 shipped but unlisted in the
README. These tests make that class of staleness fail CI instead of
waiting for a human audit: every example is linked from the README,
every internal markdown link resolves, and the version strings agree.
"""
import pathlib
import re
import unittest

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


if __name__ == "__main__":
    unittest.main()
