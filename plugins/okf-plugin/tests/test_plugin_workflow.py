from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "okf.py"
VISUALIZER_DIR = ROOT / "skills" / "document-with-okf" / "scripts"
sys.path.insert(0, str(VISUALIZER_DIR))

from document_repo import PLUGIN_VERSION, get_git_info  # noqa: E402
from visualize_okf import extract_link_details, extract_links, read_bundle, safe_script_json  # noqa: E402


class PluginWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "sample-repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "tests").mkdir()
        (self.repo / "docs").mkdir()
        (self.repo / "README.md").write_text(
            "# Sample Service\n\nA small service used to verify repository documentation and visualization.\n",
            encoding="utf-8",
        )
        (self.repo / "package.json").write_text(
            json.dumps(
                {
                    "name": "sample-service",
                    "version": "1.2.3",
                    "description": "Example service",
                    "scripts": {"test": "node --test", "start": "node src/server.js"},
                    "dependencies": {"tiny-lib": "^2.0.0"},
                }
            ),
            encoding="utf-8",
        )
        (self.repo / "pyproject.toml").write_text(
            '[project]\nname = "sample-tools"\nversion = "0.3.0"\ndependencies = ["requests>=2"]\n',
            encoding="utf-8",
        )
        (self.repo / "src" / "server.js").write_text("export const start = () => true;\n", encoding="utf-8")
        (self.repo / "src" / "worker.py").write_text("def run():\n    return True\n", encoding="utf-8")
        (self.repo / "tests" / "test_worker.py").write_text("def test_worker():\n    assert True\n", encoding="utf-8")
        (self.repo / "docs" / "operations.md").write_text("# Operations\n", encoding="utf-8")
        self.bundle = self.repo / "okf"

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def document(self) -> subprocess.CompletedProcess[str]:
        return self.run_cli("document", str(self.repo), "--out", str(self.bundle))

    def test_repository_to_strictly_valid_okf_bundle(self) -> None:
        created = self.document()
        self.assertEqual(created.returncode, 0, created.stderr + created.stdout)
        self.assertTrue((self.bundle / "repository.md").is_file())
        self.assertTrue((self.bundle / "components" / "src.md").is_file())
        self.assertTrue((self.bundle / "index.md").is_file())
        self.assertTrue((self.bundle / "log.md").is_file())
        self.assertGreaterEqual(len(list((self.bundle / "manifests").glob("*.md"))), 2)

        validated = self.run_cli("validate", str(self.bundle), "--strict")
        self.assertEqual(validated.returncode, 0, validated.stderr + validated.stdout)
        self.assertIn("Bundle is conformant with OKF v0.2", validated.stdout)

        report = self.run_cli("report", str(self.bundle))
        self.assertEqual(report.returncode, 0, report.stderr + report.stdout)
        self.assertIn("machine-confirmed", report.stdout)
        self.assertIn("draft", report.stdout)

        repository = (self.bundle / "repository.md").read_text(encoding="utf-8")
        stale_after = re.search(r'^stale_after:\s+"([^"]+)"$', repository, re.M)
        self.assertIsNotNone(stale_after)
        self.assertRegex(stale_after.group(1), r"T\d{2}:\d{2}:\d{2}Z$")

    def test_existing_curated_concept_is_preserved_without_force(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        component = self.bundle / "components" / "src.md"
        curated = component.read_text(encoding="utf-8") + "\nHuman-authored architecture note.\n"
        component.write_text(curated, encoding="utf-8")

        rerun = self.document()
        self.assertEqual(rerun.returncode, 0, rerun.stderr + rerun.stdout)
        self.assertEqual(component.read_text(encoding="utf-8"), curated)
        self.assertIn("skipped existing", rerun.stdout)

    def test_git_source_timestamp_has_an_explicit_offset(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(
            [
                "git", "-C", str(self.repo), "-c", "user.name=OKF Test",
                "-c", "user.email=okf@example.invalid", "commit", "-qm", "fixture",
            ],
            check=True,
        )

        self.assertRegex(
            get_git_info(self.repo).last_modified,
            r"T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$",
        )

    def test_visualizer_is_offline_and_contains_relationship_data(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        visualized = self.run_cli("visualize", str(self.bundle), "--title", "Sample Knowledge")
        self.assertEqual(visualized.returncode, 0, visualized.stderr + visualized.stdout)
        viewer = (self.bundle / "viz.html").read_text(encoding="utf-8")
        self.assertIn("Sample Knowledge", viewer)
        self.assertIn('id="okf-data"', viewer)
        self.assertIn("repository", viewer)
        self.assertIn("machine-confirmed", viewer)
        self.assertIn('data-view="overview"', viewer)
        self.assertIn('data-view="browse"', viewer)
        self.assertIn('data-view="relations"', viewer)
        self.assertIn('data-view="health"', viewer)
        self.assertIn("Search every concept and document", viewer)
        self.assertIn("Bundle health", viewer)
        self.assertIn("Relationship navigator", viewer)
        self.assertIn('role="doc-endnotes"', viewer)
        self.assertNotIn("cytoscape", viewer.lower())
        self.assertNotIn("fcose", viewer.lower())
        self.assertNotIn("<canvas", viewer.lower())
        self.assertNotIn("https://cdn", viewer)
        self.assertNotIn("src=\"http", viewer)
        self.assertLess(len(viewer.encode("utf-8")), 250_000)

        payload = viewer.split('<script id="okf-data" type="application/json">', 1)[1].split("</script>", 1)[0]
        data = json.loads(payload)
        self.assertIn("health", data)
        self.assertIn("categories", data["health"])
        self.assertIn("activity", data)
        self.assertGreater(len(data["health"]["categories"]), 4)

    def test_relationship_navigator_is_document_centered_and_bounded(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        visualized = self.run_cli("visualize", str(self.bundle))
        self.assertEqual(visualized.returncode, 0, visualized.stderr + visualized.stdout)
        viewer = (self.bundle / "viz.html").read_text(encoding="utf-8")

        self.assertIn('id="relation-search"', viewer)
        self.assertIn('id="relation-in-list"', viewer)
        self.assertIn('id="relation-out-list"', viewer)
        self.assertIn('class="relation-focus"', viewer)
        self.assertIn("MAX_RELATION_ROWS=50", viewer)
        self.assertIn("Show ${Math.min(MAX_RELATION_ROWS,remaining)} more", viewer)
        self.assertIn("OKF v0.2 relationships are directed but untyped", viewer)
        self.assertNotIn('<svg id="graph"', viewer)
        self.assertNotIn("force-directed", viewer.lower())

    def test_graph_extraction_ignores_code_examples_and_images(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        source = self.bundle / "repository.md"
        body = """Example only:

```markdown
[Not a relation](components/src.md)
```

![Architecture diagram](components/src.md)
"""
        self.assertEqual(extract_links(self.bundle, source, body), [])

    def test_graph_edges_preserve_markdown_label_and_section(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        source = self.bundle / "repository.md"
        body = "# Architecture\n\nSee the [source component](components/src.md).\n"
        self.assertEqual(
            extract_link_details(self.bundle, source, body),
            [{"target": "components/src", "label": "source component", "section": "Architecture"}],
        )

    def test_visualizer_exposes_attested_computation_contract(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        computation = self.bundle / "revenue.md"
        computation.write_text(
            """---
type: Attested Computation
title: Revenue calculation
description: Reproducible revenue metric.
runtime: bigquery
parameters:
  - { name: as_of, type: date, required: true }
computation: references/revenue.sql
executor: { resource: references/run.py }
attester: { resource: references/check.py }
---
# Computation
The sanctioned revenue computation.
""",
            encoding="utf-8",
        )
        bundle = read_bundle(self.bundle, date(2026, 8, 7))
        node = next(item for item in bundle["nodes"] if item["id"] == "revenue")
        self.assertEqual(node["computation"]["runtime"], "bigquery")
        self.assertEqual(node["computation"]["parameters"][0]["name"], "as_of")
        self.assertEqual(node["computation"]["attester"]["resource"], "references/check.py")

    def test_strict_validation_rejects_bare_timestamp_dates(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        repository = self.bundle / "repository.md"
        content = repository.read_text(encoding="utf-8")
        content = re.sub(r'(stale_after:\s+")\d{4}-\d{2}-\d{2}T[^\"]+(\")', r'\g<1>2026-12-31\2', content)
        repository.write_text(content, encoding="utf-8")

        validated = self.run_cli("validate", str(self.bundle), "--strict", "--today", "2026-08-24")
        self.assertEqual(validated.returncode, 1)
        self.assertIn("absolute ISO 8601 timestamp", validated.stdout)

    def test_type_must_be_a_non_empty_string(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        repository = self.bundle / "repository.md"
        content = repository.read_text(encoding="utf-8").replace(
            'type: "Software Repository"', 'type: ["Software Repository"]', 1
        )
        repository.write_text(content, encoding="utf-8")

        validated = self.run_cli("validate", str(self.bundle))
        self.assertEqual(validated.returncode, 1)
        self.assertIn("non-empty 'type' field", validated.stdout)

    def test_reserved_log_structure_is_a_conformance_requirement(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        log = self.bundle / "log.md"
        log.write_text("---\ntype: Log\n---\n" + log.read_text(encoding="utf-8"), encoding="utf-8")

        validated = self.run_cli("validate", str(self.bundle))
        self.assertEqual(validated.returncode, 1)
        self.assertIn("log.md must not carry frontmatter", validated.stdout)

    def test_unknown_frontmatter_is_allowed_and_visible(self) -> None:
        self.assertEqual(self.document().returncode, 0)
        repository = self.bundle / "repository.md"
        content = repository.read_text(encoding="utf-8").replace(
            'type: "Software Repository"\n', 'type: "Software Repository"\nowner_team: platform\n', 1
        )
        repository.write_text(content, encoding="utf-8")

        validated = self.run_cli("validate", str(self.bundle), "--strict")
        self.assertEqual(validated.returncode, 0, validated.stderr + validated.stdout)
        bundle = read_bundle(self.bundle, date(2026, 8, 24))
        node = next(item for item in bundle["nodes"] if item["id"] == "repository")
        self.assertEqual(node["extensions"]["owner_team"], "platform")

    def test_embedded_payload_cannot_close_its_script_element(self) -> None:
        encoded = safe_script_json({"body": "</script><script>alert(1)</script>"})
        self.assertNotIn("</script>", encoded)
        self.assertIn("\\u003c/script\\u003e", encoded)

    def test_portable_manifest_targets_agent_plugins_v1(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        codex_manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(manifest["name"], "okf-plugin")
        self.assertEqual(manifest["version"], codex_manifest["version"].split("+", 1)[0])
        self.assertEqual(manifest["version"], PLUGIN_VERSION)
        self.assertTrue((ROOT / "skills" / "document-with-okf" / "SKILL.md").is_file())

    def test_notice_tracks_the_canonical_okf_repository(self) -> None:
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("GoogleCloudPlatform/open-knowledge-format", notice)
        self.assertIn("ad30107", notice)
        self.assertNotIn("Cytoscape", notice)
        self.assertNotIn("fCoSE", notice)
        self.assertNotIn("GoogleCloudPlatform/knowledge-catalog", notice)


if __name__ == "__main__":
    unittest.main()
