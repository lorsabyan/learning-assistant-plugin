---
name: document-with-okf
description: Document, maintain, validate, browse, and visualize software projects and repositories as Open Knowledge Format (OKF) v0.2 bundles. Use when Codex needs to turn a codebase or monorepo into durable Markdown knowledge; describe architecture, components, manifests, APIs, schemas, workflows, decisions, or runbooks; create or update an OKF/knowledge bundle; check provenance, trust, lifecycle, freshness, links, or indexes; answer from an OKF bundle; or generate a self-contained interactive HTML knowledge explorer for human readers.
---

# Document with OKF

Represent repository knowledge as portable Markdown concept files with YAML
frontmatter. Produce artifacts that work in Git, ordinary editors, agents, and
the bundled offline human viewer.

## Choose the workflow

- **Document a project/repository:** inspect the source, seed a bundle with
  `scripts/document_repo.py`, then curate the meaningful concepts.
- **Author or update a bundle:** edit concept files directly, preserve unknown
  frontmatter, regenerate indexes, update `log.md`, and validate.
- **Visualize for humans:** validate first, then run `scripts/visualize_okf.py`.
- **Answer from a bundle:** navigate indexes progressively, read only relevant
  concepts and their links, and report trust/freshness alongside the answer.
- **Need exact conformance, provenance, lifecycle, or attestation rules:** read
  `references/OKF_SPEC.md` before editing.

All scripts are standard-library-only. Resolve paths relative to this skill
directory and invoke them with the active Python 3 executable.

## Document a repository

1. Inspect repository instructions, top-level files, manifests, docs, source,
   tests, deploy configuration, and Git metadata. Do not infer behavior from
   filenames when source or tests can establish it.
2. Choose an output bundle. Prefer `<repo>/okf` unless the repository already
   has a documentation convention such as `docs/knowledge` or the user names a
   destination.
3. Seed observable structure:

   ```bash
   python3 <skill-root>/scripts/document_repo.py <repo> --out <bundle>
   ```

   The scanner creates draft repository, component, and project-manifest
   concepts. It skips existing concept files unless `--force` is supplied.
   Never use `--force` over curated bundle content without explicit intent.
4. Curate the bundle from ground truth. The deterministic scan is a baseline,
   not finished documentation. Add concepts for stable, addressable knowledge:
   architecture, services/packages, public interfaces, data models, workflows,
   decisions, deployment, operations, and runbooks. Do not create one concept
   per source file unless individual files are the actual knowledge units.
5. Cross-link concepts with file-relative Markdown links. State relationship
   meaning in prose: owns, calls, deploys, depends on, implements, supersedes,
   or is operated by.
6. Record provenance while writing. Attribute externally sourced claims using
   `sources[].id` plus matching `[^id]` footnotes. Set `generated` to the actual
   tool/agent actor. Add `verified: { by: human:<id>, ... }` only after a person
   has genuinely confirmed the content.
7. Generate indexes, update `log.md`, validate, and render the viewer using the
   finishing sequence below.

## Shape repository concepts

Use descriptive, open types. Prefer these when they fit:

- `Software Repository` for the root project or monorepo.
- `Repository Component` for a package, service, application, library, or
  subsystem with a coherent responsibility.
- `Project Manifest` for addressable build/package metadata.
- `API Endpoint`, `Data Model`, `Workflow`, `Decision`, `Runbook`, `Playbook`,
  `Reference`, and `Attested Computation` for their ordinary meanings.

Every non-reserved concept needs frontmatter and a non-empty `type`. Also write
`title` and a one-line `description`; include `resource`, `tags`, `generated`,
`verified`, `status`, `stale_after`, and `sources` when grounded values exist.
Every timestamp-valued key (`generated.at`, `verified[].at`, `stale_after`,
`sources[].last_modified`, `usage_window.from` and `.to`) is an ISO 8601 datetime
with an explicit offset — `2026-06-30T14:00:00Z`. A bare `YYYY-MM-DD` is still
read, but do not write it; `log.md` date headings (§9) are the one place that
stays a plain date.
Unknown producer-defined keys are legal and must survive round-tripping.

For repository/component bodies, prefer this human-readable order when useful:

1. A short description stating scope and responsibility.
2. `# Architecture` or `# Responsibilities`.
3. `# Interfaces`.
4. `# Dependencies` and linked collaborators.
5. `# Operations` and `# Testing`.
6. Known limitations, migration notes, or open documentation gaps.

Use structural Markdown: tables, lists, diagrams expressed in Markdown, and
fenced examples. Cite the source rather than pasting large source-code excerpts.

## Maintain and validate a bundle

Generate or refresh progressive indexes:

```bash
python3 <skill-root>/scripts/generate_index.py <bundle>
```

Validate OKF v0.2 conformance and guidance:

```bash
python3 <skill-root>/scripts/validate_okf.py <bundle>
python3 <skill-root>/scripts/validate_okf.py <bundle> --strict
```

Use `--strict` before handoff. Fix errors. Evaluate warnings rather than
discarding intentional broken links or optional fields. Use `--report` to list
trust tier, status, and staleness:

```bash
python3 <skill-root>/scripts/validate_okf.py <bundle> --report
```

Keep `log.md` newest-first under ISO date headings. Use bold leading verbs such
as `**Creation**`, `**Update**`, and `**Deprecation**`.

## Visualize for humans

Generate the viewer after indexes and validation are current:

```bash
python3 <skill-root>/scripts/visualize_okf.py <bundle>
```

This writes `<bundle>/viz.html` by default. It is one offline HTML file with
ranked search, type/status/trust filters, rendered Markdown details, backlinks,
custom frontmatter, a bundle timeline, and visible provenance, lifecycle,
trust, and freshness signals. Its relationship navigator keeps one document in
focus between the concepts that reference it and the concepts it links to. It
preserves Markdown labels and source-section context and reveals high-degree
relationships in bounded batches, with no graph layout engine. No CDN, server,
or network request is required.

Use `--out <file>`, `--title <name>`, or `--today YYYY-MM-DD` when the user needs
another artifact path, display name, or reproducible freshness date. Open the
file in a browser only when the user asks to preview it.

## Consume and answer

1. Read the root `index.md`, then relevant subdirectory indexes.
2. Load only the concepts needed and follow their relative links.
3. Prefer `stable` concepts; treat `draft` as provisional and avoid
   `deprecated` concepts for new work.
4. Derive trust from `verified`: absent is unverified, machine-only is
   machine-confirmed, and any `human:` verifier is human-reviewed.
5. Treat a concept as stale when today is on or after `stale_after`; surface
   stale or unverified evidence in the answer.
6. Cite concept IDs used so the user can inspect the underlying files.
7. For `Attested Computation`, supply only declared parameter values, run the
   sanctioned computation through its executor, and refuse a failing
   attestation. Never rewrite the computation while consuming it.

## Finish every documentation task

1. Regenerate indexes.
2. Run normal and strict validation.
3. Generate `viz.html` when a human-facing view is requested or useful.
4. Report the bundle path, visualization path, concept/link counts, validation
   result, trust/freshness summary, and remaining curation gaps.
