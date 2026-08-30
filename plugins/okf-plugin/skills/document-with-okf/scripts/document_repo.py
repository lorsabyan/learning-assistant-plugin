#!/usr/bin/env python3
"""Create a deterministic OKF v0.2 starter bundle for a software repository.

The scanner records observable repository structure without guessing intent. It
creates draft, machine-confirmed concepts that an agent or maintainer can enrich
with architecture, operational knowledge, decisions, and human verification.

No third-party packages are required.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable


PLUGIN_VERSION = "0.4.0"
ACTOR = f"okf-plugin/{PLUGIN_VERSION}"
PROCESS_ACTOR = "process:okf-repository-scan"

DEFAULT_EXCLUDES = {
    ".cache",
    ".git",
    ".hg",
    ".idea",
    ".mypy_cache",
    ".next",
    ".nuxt",
    ".pytest_cache",
    ".ruff_cache",
    ".svn",
    ".tox",
    ".venv",
    ".vscode",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "target",
    "vendor",
}

MANIFEST_NAMES = {
    "Cargo.toml",
    "Gemfile",
    "Package.swift",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "deno.json",
    "deno.jsonc",
    "go.mod",
    "mix.exs",
    "package.json",
    "pom.xml",
    "pyproject.toml",
    "requirements.txt",
}

MONOREPO_CONTAINERS = {"apps", "crates", "libs", "modules", "packages", "services"}

EXTENSION_LANGUAGE = {
    ".c": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cs": "C#",
    ".css": "CSS",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".go": "Go",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".html": "HTML",
    ".java": "Java",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".lua": "Lua",
    ".m": "Objective-C",
    ".md": "Markdown",
    ".php": "PHP",
    ".proto": "Protocol Buffers",
    ".py": "Python",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".scala": "Scala",
    ".sh": "Shell",
    ".sql": "SQL",
    ".swift": "Swift",
    ".toml": "TOML",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".vue": "Vue",
    ".xml": "XML",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".zig": "Zig",
}

ENTRYPOINT_NAMES = {
    "Dockerfile",
    "Makefile",
    "Procfile",
    "app.py",
    "compose.yaml",
    "compose.yml",
    "docker-compose.yaml",
    "docker-compose.yml",
    "main.go",
    "main.py",
    "manage.py",
    "server.js",
    "server.ts",
}


@dataclass
class GitInfo:
    remote: str = ""
    branch: str = ""
    commit: str = ""
    last_modified: str = ""


@dataclass
class Component:
    path: Path
    files: list[Path]
    languages: Counter[str] = field(default_factory=Counter)
    concept_file: str = ""


@dataclass
class Manifest:
    path: Path
    kind: str
    metadata: dict[str, str]
    commands: list[str]
    dependencies: list[str]
    concept_file: str = ""


@dataclass
class WriteResult:
    written: list[Path] = field(default_factory=list)
    unchanged: list[Path] = field(default_factory=list)
    skipped: list[Path] = field(default_factory=list)


def run_git(repo: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def normalize_remote(remote: str) -> str:
    if remote.startswith("git@") and ":" in remote:
        host_path = remote[4:]
        host, path = host_path.split(":", 1)
        return f"https://{host}/{path.removesuffix('.git')}"
    if remote.startswith("ssh://git@"):
        return "https://" + remote[len("ssh://git@") :].removesuffix(".git")
    return remote.removesuffix(".git")


def get_git_info(repo: Path) -> GitInfo:
    remote = normalize_remote(run_git(repo, "remote", "get-url", "origin"))
    commit = run_git(repo, "rev-parse", "--short=12", "HEAD")
    branch = run_git(repo, "branch", "--show-current")
    # `%cI` is strict ISO 8601 with an explicit offset, as required for every
    # OKF timestamp-valued field. `%cs` is date-only and is only legal for
    # log.md headings.
    modified = run_git(repo, "log", "-1", "--format=%cI")
    return GitInfo(remote=remote, branch=branch, commit=commit, last_modified=modified)


def is_excluded(path: Path, repo: Path, excluded: set[str], output: Path) -> bool:
    try:
        relative = path.resolve().relative_to(repo.resolve())
    except ValueError:
        return False
    if any(part in excluded for part in relative.parts):
        return True
    try:
        path.resolve().relative_to(output.resolve())
        return True
    except ValueError:
        return False


def walk_files(repo: Path, output: Path, excluded: set[str]) -> list[Path]:
    files: list[Path] = []
    for root, dirs, names in os.walk(repo, followlinks=False):
        root_path = Path(root)
        dirs[:] = sorted(
            d
            for d in dirs
            if not is_excluded(root_path / d, repo, excluded, output)
            and not (root_path / d).is_symlink()
        )
        for name in sorted(names):
            path = root_path / name
            if path.is_symlink() or is_excluded(path, repo, excluded, output):
                continue
            files.append(path.relative_to(repo))
    return files


def language_counts(files: Iterable[Path]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for path in files:
        language = EXTENSION_LANGUAGE.get(path.suffix.lower())
        if language:
            counts[language] += 1
    return counts


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "concept"


def unique_slug(value: str, used: set[str]) -> str:
    base = slugify(value)
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}-{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def discover_components(files: list[Path], max_components: int) -> list[Component]:
    candidates: set[Path] = set()
    top_level_dirs = sorted({path.parts[0] for path in files if len(path.parts) > 1})
    for name in top_level_dirs:
        candidates.add(Path(name))
        if name in MONOREPO_CONTAINERS:
            for path in files:
                if len(path.parts) > 2 and path.parts[0] == name:
                    candidates.add(Path(name) / path.parts[1])

    components: list[Component] = []
    used: set[str] = set()
    for candidate in sorted(candidates, key=lambda p: p.as_posix()):
        members = [p for p in files if p == candidate or candidate in p.parents]
        if not members:
            continue
        component = Component(candidate, members, language_counts(members))
        component.concept_file = unique_slug(candidate.as_posix(), used) + ".md"
        components.append(component)
        if len(components) >= max_components:
            break
    return components


def safe_read_text(path: Path, limit: int = 500_000) -> str:
    try:
        if path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def clean_inline(value: object) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def parse_manifest(repo: Path, rel: Path) -> Manifest:
    path = repo / rel
    name = path.name
    metadata: dict[str, str] = {}
    commands: list[str] = []
    dependencies: list[str] = []
    text = safe_read_text(path)
    kind = name

    if name in {"package.json", "composer.json", "deno.json"}:
        try:
            payload = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            payload = {}
        if isinstance(payload, dict):
            for key in ("name", "version", "description", "license", "packageManager"):
                if payload.get(key) is not None:
                    metadata[key] = clean_inline(payload[key])
            scripts = payload.get("scripts")
            if isinstance(scripts, dict):
                commands = [f"{key}: {clean_inline(value)}" for key, value in sorted(scripts.items())]
            for section in ("dependencies", "devDependencies", "require", "require-dev"):
                values = payload.get(section)
                if isinstance(values, dict):
                    dependencies.extend(f"{key} ({clean_inline(value)})" for key, value in sorted(values.items()))
    elif name in {"pyproject.toml", "Cargo.toml"}:
        try:
            import tomllib

            payload = tomllib.loads(text)
        except Exception:  # TOML errors and older Python are non-fatal inventory gaps.
            payload = {}
        section = payload.get("project") if name == "pyproject.toml" else payload.get("package")
        if not isinstance(section, dict) and name == "pyproject.toml":
            section = payload.get("tool", {}).get("poetry", {}) if isinstance(payload.get("tool"), dict) else {}
        if isinstance(section, dict):
            for key in ("name", "version", "description", "requires-python", "edition", "license"):
                if section.get(key) is not None:
                    metadata[key] = clean_inline(section[key])
            raw_deps = section.get("dependencies")
            if isinstance(raw_deps, list):
                dependencies.extend(clean_inline(item) for item in raw_deps)
            elif isinstance(raw_deps, dict):
                dependencies.extend(f"{key} ({clean_inline(value)})" for key, value in sorted(raw_deps.items()))
        if name == "pyproject.toml":
            scripts = section.get("scripts") if isinstance(section, dict) else None
            if isinstance(scripts, dict):
                commands = [f"{key}: {clean_inline(value)}" for key, value in sorted(scripts.items())]
    elif name == "go.mod":
        module = re.search(r"(?m)^module\s+(.+)$", text)
        version = re.search(r"(?m)^go\s+(.+)$", text)
        if module:
            metadata["module"] = module.group(1).strip()
        if version:
            metadata["go"] = version.group(1).strip()
        dependencies = sorted(re.findall(r"(?m)^\s*([\w./-]+)\s+v[\w.+-]+(?:\s+//.*)?$", text))
    elif name == "pom.xml":
        for key in ("groupId", "artifactId", "version", "description"):
            match = re.search(rf"<{key}>([^<]+)</{key}>", text)
            if match:
                metadata[key] = clean_inline(match.group(1))
        dependencies = sorted(set(re.findall(r"<artifactId>([^<]+)</artifactId>", text)))[1:]
    elif name == "requirements.txt":
        dependencies = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith(("#", "-"))
        ]
    elif name == "Package.swift":
        package = re.search(r"name:\s*\"([^\"]+)\"", text)
        if package:
            metadata["name"] = package.group(1)
        dependencies = sorted(set(re.findall(r"\.package\([^\n]*?(?:url:\s*)?\"([^\"]+)\"", text)))
    else:
        title = next((line.strip() for line in text.splitlines() if line.strip()), "")
        if title:
            metadata["declaration"] = title[:200]

    return Manifest(rel, kind, metadata, commands[:50], dependencies[:100])


def discover_manifests(repo: Path, files: list[Path], max_manifests: int) -> list[Manifest]:
    manifests = [parse_manifest(repo, path) for path in files if path.name in MANIFEST_NAMES]
    manifests = manifests[:max_manifests]
    used: set[str] = set()
    for manifest in manifests:
        manifest.concept_file = unique_slug(manifest.path.as_posix(), used) + ".md"
    return manifests


def read_repository_summary(repo: Path) -> tuple[str, Path | None]:
    readmes = sorted(
        (path for path in repo.iterdir() if path.is_file() and path.name.lower().startswith("readme")),
        key=lambda p: (p.name.lower() != "readme.md", p.name.lower()),
    )
    for readme in readmes:
        text = safe_read_text(readme)
        body = re.sub(r"(?s)^---\s*.*?\n---\s*", "", text).strip()
        paragraphs = re.split(r"\n\s*\n", body)
        for paragraph in paragraphs:
            paragraph = re.sub(r"^#+\s*", "", paragraph.strip())
            paragraph = re.sub(r"!\[[^]]*\]\([^)]*\)", "", paragraph)
            paragraph = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", paragraph)
            paragraph = clean_inline(paragraph)
            if len(paragraph) >= 30:
                return paragraph[:600], readme.relative_to(repo)
    return "", None


def yaml_string(value: object) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def frontmatter(
    *,
    concept_type: str,
    title: str,
    description: str,
    tags: list[str],
    generated_at: str,
    stale_after: str,
    resource: str = "",
    source_resource: str = "repo-scan:.",
    source_title: str = "Repository scan",
    source_modified: str = "",
) -> str:
    lines = [
        "---",
        f"type: {yaml_string(concept_type)}",
        f"title: {yaml_string(title)}",
        f"description: {yaml_string(description)}",
    ]
    if resource:
        lines.append(f"resource: {yaml_string(resource)}")
    lines.extend(
        [
            "tags: " + json.dumps(tags, ensure_ascii=False),
            f"generated: {{ by: {yaml_string(ACTOR)}, at: {yaml_string(generated_at)} }}",
            f"verified: {{ by: {yaml_string(PROCESS_ACTOR)}, at: {yaml_string(generated_at)} }}",
            "status: draft",
            f"stale_after: {yaml_string(stale_after)}",
            "sources:",
            "  - id: repository-scan",
            f"    resource: {yaml_string(source_resource)}",
            f"    title: {yaml_string(source_title)}",
            f"    author: {yaml_string(PROCESS_ACTOR)}",
        ]
    )
    if source_modified:
        lines.append(f"    last_modified: {yaml_string(source_modified)}")
    lines.extend(["---", ""])
    return "\n".join(lines)


def markdown_link(label: str, target: str) -> str:
    return f"[{label.replace('[', '').replace(']', '')}]({target.replace(' ', '%20')})"


def relative_source_link(bundle_file: Path, source_file: Path) -> str:
    return Path(os.path.relpath(source_file, start=bundle_file.parent)).as_posix()


def format_languages(counts: Counter[str], limit: int = 4) -> str:
    return ", ".join(f"{name} ({count})" for name, count in counts.most_common(limit)) or "Other"


def render_repository(
    repo: Path,
    output: Path,
    name: str,
    files: list[Path],
    components: list[Component],
    manifests: list[Manifest],
    git: GitInfo,
    summary: str,
    readme: Path | None,
    generated_at: str,
    stale_after: str,
) -> str:
    description = summary or f"Structural documentation for the {name} software repository."
    resource = git.remote
    text = frontmatter(
        concept_type="Software Repository",
        title=name,
        description=description[:500],
        tags=["software", "repository", "architecture"],
        generated_at=generated_at,
        stale_after=stale_after,
        resource=resource,
        source_resource=resource or "repo-scan:.",
        source_title="Repository source and metadata",
        source_modified=git.last_modified,
    )
    revision = git.commit or "working tree"
    branch = f" on `{git.branch}`" if git.branch else ""
    lines = [
        text,
        f"This bundle describes `{name}` at revision `{revision}`{branch}. "
        "It is a machine-generated structural baseline; maintainers should add intent, "
        "trade-offs, runtime behavior, and human verification before treating it as authoritative.[^repository-scan]",
        "",
        "# Purpose",
        "",
        description,
    ]
    if readme:
        repository_doc = output / "repository.md"
        target = relative_source_link(repository_doc, repo / readme)
        lines.extend(["", f"Source overview: {markdown_link(readme.as_posix(), target)}."])

    lines.extend(
        [
            "",
            "# Repository profile",
            "",
            "| Signal | Value |",
            "|---|---|",
            f"| Files scanned | {len(files)} |",
            f"| Revision | `{revision}` |",
            f"| Branch | `{git.branch or 'unknown'}` |",
            f"| Languages and formats | {format_languages(language_counts(files), 8)} |",
            f"| Components documented | {len(components)} |",
            f"| Project manifests documented | {len(manifests)} |",
            "",
            "# Components",
            "",
        ]
    )
    if components:
        lines.extend(
            [
                "| Component | Files | Dominant languages/formats |",
                "|---|---:|---|",
                *[
                    f"| {markdown_link(component.path.as_posix(), 'components/' + component.concept_file)} "
                    f"| {len(component.files)} | {format_languages(component.languages)} |"
                    for component in components
                ],
            ]
        )
    else:
        lines.append("No component directories were detected.")

    lines.extend(["", "# Project manifests", ""])
    if manifests:
        lines.extend(
            f"* {markdown_link(manifest.path.as_posix(), 'manifests/' + manifest.concept_file)}"
            for manifest in manifests
        )
    else:
        lines.append("No recognized project manifests were detected.")

    entrypoints = [path for path in files if path.name in ENTRYPOINT_NAMES or path.name == "__main__.py"][:30]
    lines.extend(["", "# Likely entry points", ""])
    if entrypoints:
        for path in entrypoints:
            target = relative_source_link(output / "repository.md", repo / path)
            lines.append(f"* {markdown_link(path.as_posix(), target)}")
    else:
        lines.append("No conventional entry-point filenames were detected; inspect the project manifests and source tree.")

    lines.extend(
        [
            "",
            "# Curation checklist",
            "",
            "* Explain the runtime architecture and data flow.",
            "* Record setup, test, deployment, and operational commands.",
            "* Link key modules, APIs, schemas, decisions, runbooks, and owners.",
            "* Replace `draft` with `stable` only after review.",
            "* Add a `human:<id>` verification event after a person confirms the content.",
            "",
            "[^repository-scan]: Repository source and metadata",
            "",
        ]
    )
    return "\n".join(lines)


def render_component(
    repo: Path,
    output: Path,
    component: Component,
    generated_at: str,
    stale_after: str,
    git: GitInfo,
) -> str:
    path = component.path.as_posix()
    description = f"Structural inventory of the `{path}` repository component containing {len(component.files)} scanned files."
    concept_path = output / "components" / component.concept_file
    text = frontmatter(
        concept_type="Repository Component",
        title=path,
        description=description,
        tags=["software", "component", *[name.lower().replace(" ", "-") for name, _ in component.languages.most_common(3)]],
        generated_at=generated_at,
        stale_after=stale_after,
        source_resource=f"repo-tree:{path}",
        source_title=f"Repository subtree {path}",
        source_modified=git.last_modified,
    )
    representatives = sorted(
        component.files,
        key=lambda p: (
            p.name.lower() not in {"readme.md", "package.json", "pyproject.toml", "cargo.toml", "go.mod"},
            len(p.parts),
            p.as_posix(),
        ),
    )[:25]
    lines = [
        text,
        f"`{path}` is part of the [{repo.name} repository](../repository.md). "
        "This concept records observable structure only; add the component's responsibilities, boundaries, and collaborators.[^repository-scan]",
        "",
        "# Profile",
        "",
        "| Signal | Value |",
        "|---|---|",
        f"| Files scanned | {len(component.files)} |",
        f"| Languages and formats | {format_languages(component.languages, 8)} |",
        "",
        "# Representative files",
        "",
    ]
    for file in representatives:
        target = relative_source_link(concept_path, repo / file)
        lines.append(f"* {markdown_link(file.as_posix(), target)}")
    lines.extend(
        [
            "",
            "# Maintainer notes",
            "",
            "* Responsibility: needs curation.",
            "* Public interfaces: needs curation.",
            "* Runtime dependencies: needs curation.",
            "* Test and operational ownership: needs curation.",
            "",
            "[^repository-scan]: Repository subtree scan",
            "",
        ]
    )
    return "\n".join(lines)


def render_manifest(
    repo: Path,
    output: Path,
    manifest: Manifest,
    generated_at: str,
    stale_after: str,
    git: GitInfo,
) -> str:
    path = manifest.path.as_posix()
    description = f"Project metadata, commands, and declared dependencies extracted from `{path}`."
    concept_path = output / "manifests" / manifest.concept_file
    source_link = relative_source_link(concept_path, repo / manifest.path)
    text = frontmatter(
        concept_type="Project Manifest",
        title=path,
        description=description,
        tags=["software", "manifest", slugify(manifest.kind)],
        generated_at=generated_at,
        stale_after=stale_after,
        source_resource=f"repo-file:{path}",
        source_title=f"Project manifest {path}",
        source_modified=git.last_modified,
    )
    lines = [
        text,
        f"This concept summarizes {markdown_link(path, source_link)} and links back to the "
        f"[{repo.name} repository](../repository.md). Values are extracted mechanically.[^repository-scan]",
        "",
        "# Metadata",
        "",
    ]
    if manifest.metadata:
        lines.extend(["| Field | Value |", "|---|---|"])
        for key, value in sorted(manifest.metadata.items()):
            escaped_value = value.replace("|", "\\|")
            lines.append(f"| `{key}` | {escaped_value} |")
    else:
        lines.append("No common metadata fields were extracted.")

    lines.extend(["", "# Commands", ""])
    if manifest.commands:
        lines.extend("* `{}`".format(command.replace("`", "'")) for command in manifest.commands)
    else:
        lines.append("No conventional commands were extracted; inspect the source manifest.")

    lines.extend(["", "# Declared dependencies", ""])
    if manifest.dependencies:
        lines.extend("* `{}`".format(dependency.replace("`", "'")) for dependency in manifest.dependencies)
    else:
        lines.append("No dependencies were extracted from this manifest.")
    lines.extend(["", "[^repository-scan]: Project manifest scan", ""])
    return "\n".join(lines)


def write_text(path: Path, content: str, *, force: bool, dry_run: bool, result: WriteResult) -> None:
    content = content.rstrip() + "\n"
    if path.exists():
        try:
            existing = path.read_text(encoding="utf-8")
        except OSError:
            existing = ""
        if existing == content:
            result.unchanged.append(path)
            return
        if not force:
            result.skipped.append(path)
            return
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    result.written.append(path)


def update_log(output: Path, generated_on: str, result: WriteResult, dry_run: bool) -> None:
    if not result.written:
        return
    path = output / "log.md"
    detail = f"* **Update**: Scanned repository structure and refreshed {len(result.written)} generated concept file(s)."
    if path.exists():
        existing = path.read_text(encoding="utf-8")
        heading = f"## {generated_on}"
        if heading in existing:
            if detail in existing:
                return
            content = existing.replace(heading, f"{heading}\n{detail}", 1)
        else:
            title = "# Directory Update Log"
            remainder = existing[len(title) :].lstrip() if existing.startswith(title) else existing
            content = f"{title}\n\n{heading}\n{detail}\n\n{remainder.rstrip()}\n"
    else:
        content = f"# Directory Update Log\n\n## {generated_on}\n{detail}\n"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def generate_bundle(args: argparse.Namespace) -> tuple[WriteResult, Path]:
    repo = args.repository.expanduser().resolve()
    if not repo.is_dir():
        raise ValueError(f"repository directory not found: {repo}")
    output = (args.out or (repo / "okf")).expanduser().resolve()
    if output == repo:
        raise ValueError("output must be a subdirectory of the repository or a separate directory")

    excluded = DEFAULT_EXCLUDES | set(args.exclude)
    files = walk_files(repo, output, excluded)
    components = discover_components(files, args.max_components)
    manifests = discover_manifests(repo, files, args.max_manifests)
    git = get_git_info(repo)
    summary, readme = read_repository_summary(repo)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    generated_at = now.isoformat().replace("+00:00", "Z")
    stale_after = (now + timedelta(days=args.stale_days)).isoformat().replace("+00:00", "Z")
    bundle_name = args.name or repo.name
    result = WriteResult()

    repository_content = render_repository(
        repo,
        output,
        bundle_name,
        files,
        components,
        manifests,
        git,
        summary,
        readme,
        generated_at,
        stale_after,
    )
    write_text(output / "repository.md", repository_content, force=args.force, dry_run=args.dry_run, result=result)
    for component in components:
        write_text(
            output / "components" / component.concept_file,
            render_component(repo, output, component, generated_at, stale_after, git),
            force=args.force,
            dry_run=args.dry_run,
            result=result,
        )
    for manifest in manifests:
        write_text(
            output / "manifests" / manifest.concept_file,
            render_manifest(repo, output, manifest, generated_at, stale_after, git),
            force=args.force,
            dry_run=args.dry_run,
            result=result,
        )

    marker = {
        "format": "okf-repository-scan",
        "formatVersion": 1,
        "okfVersion": "0.2",
        "repository": str(repo),
        "generatedBy": ACTOR,
    }
    write_text(
        output / ".okf-plugin.json",
        json.dumps(marker, indent=2, sort_keys=True),
        force=True,
        dry_run=args.dry_run,
        result=result,
    )
    update_log(output, date.today().isoformat(), result, args.dry_run)

    if not args.dry_run:
        scripts_dir = Path(__file__).resolve().parent
        sys.path.insert(0, str(scripts_dir))
        from generate_index import generate

        generate(output, check=False, rebuild=False)
    return result, output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repository", type=Path, help="repository or project directory to scan")
    parser.add_argument("--out", type=Path, help="OKF bundle directory (default: <repository>/okf)")
    parser.add_argument("--name", help="display name for the repository concept")
    parser.add_argument("--exclude", action="append", default=[], help="directory name to exclude; repeatable")
    parser.add_argument("--max-components", type=int, default=60, help="maximum component concepts (default: 60)")
    parser.add_argument("--max-manifests", type=int, default=100, help="maximum manifest concepts (default: 100)")
    parser.add_argument("--stale-days", type=int, default=90, help="days until generated concepts become stale (default: 90)")
    parser.add_argument("--force", action="store_true", help="replace existing generated concept files")
    parser.add_argument("--dry-run", action="store_true", help="report planned writes without modifying files")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.max_components < 1 or args.max_manifests < 1 or args.stale_days < 1:
        print("error: limits and --stale-days must be positive", file=sys.stderr)
        return 2
    try:
        result, output = generate_bundle(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    verb = "would write" if args.dry_run else "wrote"
    print(f"{output}: {verb} {len(result.written)}, unchanged {len(result.unchanged)}, skipped {len(result.skipped)}")
    for path in result.skipped:
        print(f"skipped existing {path.relative_to(output)} (use --force to replace)")
    if not args.dry_run:
        print("Next: enrich the draft concepts, validate the bundle, then generate viz.html.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
