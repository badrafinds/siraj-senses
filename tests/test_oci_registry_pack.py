"""OCI / MCP Registry pack guards: the Dockerfile ownership
label, server.json and the publish workflow must agree, or
the registry rejects the publish. Drift here is silent until
release day, so it is pinned by tests instead."""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).parents[1]


class OciRegistryPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dockerfile = (ROOT / "Dockerfile").read_text()
        cls.server = json.loads((ROOT / "server.json").read_text())
        cls.workflow = (ROOT / ".github" / "workflows"
                        / "mcp-registry.yml").read_text()
        cls.pyproject = (ROOT / "pyproject.toml").read_text()

    def test_label_matches_server_name(self):
        label = re.search(
            r'io\.modelcontextprotocol\.server\.name="([^"]+)"',
            self.dockerfile)
        self.assertIsNotNone(label)
        self.assertEqual(label.group(1), self.server["name"])

    def test_oci_identifier_matches_version(self):
        oci = [p for p in self.server["packages"]
               if p.get("registryType") == "oci"]
        self.assertEqual(len(oci), 1)
        self.assertTrue(
            oci[0]["identifier"].endswith(
                ":" + self.server["version"]))
        self.assertEqual(oci[0]["transport"], {"type": "stdio"})

    def test_server_version_matches_pyproject(self):
        version = re.search(r'^version = "([^"]+)"',
                            self.pyproject, re.M)
        self.assertEqual(version.group(1), self.server["version"])

    def test_no_unpublished_pypi_package_claimed(self):
        # The registry validates packages live; claiming the
        # PyPI package before it exists fails the publish.
        # Re-add the pypi entry only once PyPI serves it.
        kinds = [p.get("registryType")
                 for p in self.server["packages"]]
        self.assertNotIn("pypi", kinds)

    def test_entrypoint_serves_mcp_stdio(self):
        self.assertIn(
            'ENTRYPOINT ["python", "-m", "siraj_senses.cli"]',
            self.dockerfile)
        self.assertIn('CMD ["mcp"]', self.dockerfile)
        self.assertIn("USER siraj", self.dockerfile)

    def test_workflow_oidc_no_stored_secrets(self):
        self.assertIn("id-token: write", self.workflow)
        self.assertIn("packages: write", self.workflow)
        self.assertIn("mcp-publisher login github-oidc",
                      self.workflow)
        self.assertIn("mcp-publisher validate", self.workflow)
        self.assertIn("mcp-publisher publish", self.workflow)
        # Only the built-in GITHUB_TOKEN may be referenced.
        secrets = set(re.findall(r"secrets\.([A-Z_]+)",
                                 self.workflow))
        self.assertEqual(secrets, {"GITHUB_TOKEN"})

    def test_docs_name_the_published_install_routes(self):
        # Maintenance 2027-01-02: the registry listing went
        # live but README/SUPPORT still said source-only.
        # The docs must name the exact OCI identifier and
        # registry name from server.json, not a stale copy.
        oci = [p for p in self.server["packages"]
               if p.get("registryType") == "oci"][0]
        for doc in ("README.md", "SUPPORT.md"):
            text = (ROOT / doc).read_text()
            self.assertIn(oci["identifier"], text, doc)
            self.assertIn(self.server["name"], text, doc)

    def test_roadmap_registry_done_pypi_still_open(self):
        # Registry done via OCI does not make PyPI done;
        # claiming pip install before it serves is the
        # exact fake this repo refuses.
        roadmap = (ROOT / "ROADMAP.md").read_text()
        self.assertIn("- [x] MCP Registry listing", roadmap)
        self.assertIn("- [ ] PyPI publish", roadmap)

    def test_workflow_image_matches_server_json(self):
        oci = [p for p in self.server["packages"]
               if p.get("registryType") == "oci"][0]
        image = oci["identifier"].rsplit(":", 1)[0]
        self.assertIn(image + ":", self.workflow)


if __name__ == "__main__":
    unittest.main()
