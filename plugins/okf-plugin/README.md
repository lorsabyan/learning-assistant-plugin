# OKF Plugin

Document software projects and repositories as [Open Knowledge Format (OKF)
v0.2](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107/SPEC.md)
bundles, then explore the result in a professional, self-contained HTML
knowledge explorer.

The package follows the [Agent Plugins 1.0.0
specification](https://agent-plugins.org/specification) with a root
`plugin.json` and a standard Agent Skill under `skills/`. It also carries the
Codex-specific `.codex-plugin/plugin.json` manifest, so one checkout can be
used by portable Agent Plugins clients and Codex.

## What it does

- Inspects a codebase or monorepo and creates draft OKF concepts for the
  repository, components, and project manifests.
- Guides an agent to curate architecture, interfaces, data models, workflows,
  decisions, runbooks, and provenance from source and tests.
- Validates OKF v0.2, including trust, lifecycle, freshness, sources, links,
  footnotes, indexes, and attested-computation guidance.
- Produces `viz.html`: one offline file with ranked full-text search, a readable
  documentation browser, provenance and attested-computation details, a
  document-centered relationship navigator, a bundle timeline, and actionable bundle-health
  diagnostics. It has no CDN, backend, or browser-side data upload.

The relationship navigator intentionally avoids a global force graph. It shows
one selected document between its incoming and outgoing links, preserves the
Markdown label and source section for every edge, and renders high-degree
concepts in incremental batches. The result is deterministic, keyboard
accessible, and fast even when the bundle itself is large.

## Official OKF conformance

The validator follows the canonical v0.2 specification at upstream commit
[`ad30107`](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/ad30107/SPEC.md):

- Every non-reserved Markdown document must have parseable YAML frontmatter
  with a non-empty string `type`.
- `index.md` and `log.md` are checked as reserved structural documents.
- Every timestamp-valued OKF field must be an ISO 8601 datetime with an
  explicit offset. Date-only values are accepted only for `log.md` headings.
- Unknown concept types and producer-defined frontmatter keys are accepted and
  shown in the viewer.
- Missing optional trust, provenance, lifecycle, and computation fields do not
  make a bundle non-conformant. `--strict` promotes their guidance warnings for
  teams that want a stronger authoring gate.
- Broken links remain conformant, as required by the specification, but are
  surfaced as navigation warnings.

## Use it through an agent

Example prompts after installing or loading the plugin:

- “Document this repository with OKF and show me the human visualization.”
- “Update the OKF bundle for the new payments service and validate it.”
- “Which concepts are stale or still need human review?”
- “Generate an offline human viewer for this bundle.”

The bundled skill is [`document-with-okf`](skills/document-with-okf/SKILL.md).

## Use the CLI directly

Only Python 3 is required.

```bash
python3 scripts/okf.py document /path/to/repository --out /path/to/repository/okf
python3 scripts/okf.py validate /path/to/repository/okf --strict
python3 scripts/okf.py report /path/to/repository/okf
python3 scripts/okf.py visualize /path/to/repository/okf
```

Open `/path/to/repository/okf/viz.html` in any modern browser. Run
`python3 scripts/okf.py --help` for the other commands and each command's full
options.

The repository scanner is intentionally conservative. Generated concepts are
`draft` and machine-confirmed; the agent or maintainer should add intent,
relationships, operational knowledge, and real human verification. Existing
concept files are preserved unless `--force` is explicitly supplied.

## Package layout

```text
plugin.json                       portable Agent Plugins manifest
.codex-plugin/plugin.json         Codex manifest
skills/document-with-okf/
  SKILL.md                        agent workflow
  references/OKF_SPEC.md          pinned OKF v0.2 specification
  scripts/document_repo.py        repository producer
  scripts/validate_okf.py         bundle validator and trust report
  scripts/generate_index.py       progressive index generator
  scripts/visualize_okf.py        offline interactive viewer generator
  assets/okf_viewer.html          bundled viewer application
scripts/okf.py                    human-facing command dispatcher
```

## Development

Run all tests and both plugin validators:

```bash
python3 -m unittest discover -s tests -v
python3 /path/to/skill-creator/scripts/quick_validate.py skills/document-with-okf
python3 /path/to/plugin-creator/scripts/validate_plugin.py .
```

### Vendored from okf-skill

Two files here are byte-identical copies from
[lorsabyan/okf-skill](https://github.com/lorsabyan/okf-skill):

| here | there |
|---|---|
| `skills/document-with-okf/scripts/generate_index.py` | `okf/scripts/generate_index.py` |
| `skills/document-with-okf/references/OKF_SPEC.md` | `okf/references/SPEC.md` |

`.github/workflows/skill-sync.yml` checks that weekly and opens an issue
labelled `skill-sync` when either drifts. The validator is intentionally owned
by this plugin because it applies the canonical `ad30107` datetime and reserved-
file rules strictly and has repository-level regression coverage here.

This repo deliberately does **not** watch
[GoogleCloudPlatform/open-knowledge-format](https://github.com/GoogleCloudPlatform/open-knowledge-format)
itself. okf-skill already does, with a pinned spec and a drift job; a second
independent watcher here would be a third copy of the same concern and could
reach a different conclusion. Following okf-skill is one relationship instead
of two.

If a vendored file ever needs to diverge on purpose, it stops being vendored:
say so here and drop it from the map in the workflow, so the divergence is a
recorded decision rather than a weekly reminder.

The project is licensed under Apache-2.0. See [NOTICE](NOTICE) for upstream
attribution.
