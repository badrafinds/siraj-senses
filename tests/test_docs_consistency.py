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
