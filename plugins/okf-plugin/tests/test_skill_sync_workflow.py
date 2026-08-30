"""Tests for the skill-sync workflow.

This repo vendors two files from lorsabyan/okf-skill byte-identical. Nothing
checked that until now, and they had in fact drifted: okf-skill fixed a
validator bug that this repo's identical copy still carried.

The workflow files an issue, so its failure modes are the usual ones — filing a
duplicate every week, or going quiet when it should speak. These assert the
properties that prevent both, and run the shipped shell against a stub `gh`.

The map itself gets a test of its own. A renamed or moved vendored file would
otherwise turn into a runtime error once a week rather than a failure here.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "skill-sync.yml"
WORKFLOW = WORKFLOW_PATH.read_text(encoding="utf-8")


def extract_run_block(step_name: str) -> str:
    """Pull a step's `run:` script out of the workflow, dedented.

    Extracting rather than transcribing means these tests exercise the shipped
    script; a copy would drift the first time the workflow changed."""
    at = WORKFLOW.index(f"- name: {step_name}")
    run_at = WORKFLOW.index("run: |", at) + len("run: |\n")
    lines = []
    for line in WORKFLOW[run_at:].splitlines():
        if line.strip() and not line.startswith(" " * 10):
            break
        lines.append(line[10:])
    return "\n".join(lines)


def vendoring_map() -> list[tuple[str, str]]:
    """The (ours, theirs) pairs the workflow compares, read from the workflow."""
    block = extract_run_block("Compare the vendored copies against okf-skill")
    start = block.index("printf '%s\\n'")
    end = block.index("> pairs.txt", start)
    pairs = re.findall(r'"([^"]+) ([^"]+)"', block[start:end])
    return [(ours, theirs) for ours, theirs in pairs]


class WorkflowShape(unittest.TestCase):
    def test_workflow_exists(self):
        self.assertTrue(WORKFLOW_PATH.is_file())

    def test_runs_on_a_schedule_not_on_push(self):
        """It watches okf-skill's commits, not this repo's, so a push trigger
        would answer a question nobody asked and stay silent on the real one."""
        self.assertIn("schedule:", WORKFLOW)
        self.assertIn("cron:", WORKFLOW)
        self.assertNotIn("push:", WORKFLOW)

    def test_can_be_dispatched_manually(self):
        self.assertIn("workflow_dispatch:", WORKFLOW)

    def test_requests_issue_write_but_not_contents_write(self):
        self.assertIn("issues: write", WORKFLOW)
        self.assertIn("contents: read", WORKFLOW)
        self.assertNotIn("contents: write", WORKFLOW)

    def test_targets_okf_skill(self):
        self.assertIn("SKILL_REPO: lorsabyan/okf-skill", WORKFLOW)

    def test_finds_an_existing_issue_before_creating_one(self):
        """Without the lookup this files a fresh issue every Monday."""
        self.assertIn("gh issue list", WORKFLOW)
        self.assertLess(
            WORKFLOW.index("gh issue list"),
            WORKFLOW.index("gh issue create"),
            "must look for an open issue before creating one",
        )

    def test_refreshes_closes_and_labels(self):
        self.assertIn("gh issue edit", WORKFLOW)
        self.assertIn("gh issue close", WORKFLOW)
        self.assertIn("gh label create", WORKFLOW)

    def test_reports_how_much_of_a_diff_it_dropped(self):
        """A truncated diff that does not say it was truncated reads as a small
        change."""
        self.assertIn("more diff line(s) not shown", WORKFLOW)

    def test_errors_when_a_mapped_file_is_missing_upstream(self):
        """Silently skipping it would report 'in sync' for a file that is gone."""
        self.assertIn("the vendoring map is stale", WORKFLOW)


class VendoringMap(unittest.TestCase):
    def test_map_is_not_empty(self):
        self.assertTrue(vendoring_map(), "could not parse the pair map out of the workflow")

    def test_every_vendored_path_exists_in_this_repo(self):
        missing = [ours for ours, _ in vendoring_map() if not (ROOT / ours).is_file()]
        self.assertEqual(missing, [], "vendoring map points at files this repo does not have")

    def test_covers_the_two_byte_identical_files(self):
        """The index generator and spec remain byte-identical vendored files.
        The plugin validator deliberately follows stricter local policy."""
        ours = {o for o, _ in vendoring_map()}
        for expected in (
            "skills/document-with-okf/scripts/generate_index.py",
            "skills/document-with-okf/references/OKF_SPEC.md",
        ):
            self.assertIn(expected, ours)
        self.assertNotIn("skills/document-with-okf/scripts/validate_okf.py", ours)

    def test_the_spec_is_mapped_across_its_rename(self):
        pairs = dict(vendoring_map())
        self.assertEqual(
            pairs["skills/document-with-okf/references/OKF_SPEC.md"],
            "okf/references/SPEC.md",
            "the spec is vendored under a different name; the map must say so",
        )


class IssueLifecycle(unittest.TestCase):
    """Run the real shell block against a stub `gh` and assert which calls it
    makes. Covers the four states the step has to distinguish."""

    SCRIPT = None

    @classmethod
    def setUpClass(cls):
        cls.SCRIPT = extract_run_block("Open, refresh, or close the sync issue")

    def run_step(self, count: int, existing: str = ""):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            calls = work / "calls.log"
            stub = work / "bin" / "gh"
            stub.parent.mkdir()
            stub.write_text(
                "#!/bin/sh\n"
                f'echo "$@" >> "{calls}"\n'
                'if [ "$1" = "issue" ] && [ "$2" = "list" ]; then\n'
                f'  printf "%s" "{existing}"\n'
                "fi\n"
                "exit 0\n"
            )
            stub.chmod(0o755)
            (work / "diffs.md").write_text("<details><summary>x</summary></details>\n")
            result = subprocess.run(
                ["bash", "-c", self.SCRIPT],
                cwd=work,
                capture_output=True,
                text=True,
                env={
                    "PATH": f"{stub.parent}:/usr/bin:/bin:/usr/sbin:/sbin",
                    "SYNC_LABEL": "skill-sync",
                    "SKILL_REPO": "lorsabyan/okf-skill",
                    "SKILL_HEAD": "fa4a80e",
                    "COUNT": str(count),
                },
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            log = calls.read_text() if calls.exists() else ""
            body = (work / "issue.md").read_text() if (work / "issue.md").exists() else ""
            return log, body, result.stdout

    def test_drift_with_no_open_issue_creates_one(self):
        log, body, _ = self.run_step(count=2)
        self.assertIn("issue create", log)
        self.assertNotIn("issue edit", log)
        self.assertIn("**2** vendored file(s)", body)

    def test_drift_with_an_open_issue_edits_instead_of_duplicating(self):
        log, _, _ = self.run_step(count=2, existing="42")
        self.assertIn("issue edit 42", log)
        self.assertNotIn("issue create", log)

    def test_back_in_sync_closes_the_open_issue(self):
        log, _, _ = self.run_step(count=0, existing="42")
        self.assertIn("issue close 42", log)

    def test_in_sync_with_nothing_open_does_nothing(self):
        log, _, out = self.run_step(count=0)
        self.assertNotIn("issue create", log)
        self.assertNotIn("issue close", log)
        self.assertIn("In sync", out)

    def test_body_says_which_side_the_diff_reads_from(self):
        """`-` and `+` are meaningless without knowing which repo is which."""
        _log, body, _ = self.run_step(count=1)
        self.assertIn("`-` for our side and `+` for theirs", body)


if __name__ == "__main__":
    unittest.main()
