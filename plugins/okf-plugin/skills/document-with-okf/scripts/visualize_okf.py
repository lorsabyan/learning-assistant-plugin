#!/usr/bin/env python3
"""Render an OKF bundle as a self-contained, offline knowledge explorer.

The generated HTML embeds the complete bundle, needs no CDN or backend, and
combines a reader, ranked full-text search, document-centered relationships,
provenance, trust/lifecycle signals, and an actionable bundle-health report.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate_okf import (  # noqa: E402
    FENCED_BLOCK_RE,
    RESERVED,
    check_bundle,
    parse_frontmatter,
    stale_since,
    trust_tier,
)


LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(<?([^)>\s]+)>?(?:\s+[\"'][^\"']*[\"'])?\)")
HEADING_RE = re.compile(r"^#{1,6}\s+\S", re.M)
WORD_RE = re.compile(r"\b[\w'-]+\b", re.UNICODE)
LOG_DATE_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")
LOG_ENTRY_RE = re.compile(r"^\s*[*+-]\s+(.+?)\s*$")
STANDARD_FRONTMATTER_KEYS = {
    "type", "title", "description", "resource", "tags", "sources", "usage_window",
    "generated", "verified", "status", "stale_after", "runtime", "parameters",
    "computation", "executor", "attester", "timestamp",
}
PALETTE = {
    "Software Repository": "#3157d5",
    "Repository Component": "#5c74de",
    "Project Manifest": "#d65c2f",
    "API Endpoint": "#00897b",
    "Attested Computation": "#8a4fb5",
    "BigQuery Dataset": "#7458c8",
    "BigQuery Table": "#2f7ac7",
    "Dataset": "#7458c8",
    "Decision": "#a56224",
    "Metric": "#c13d7c",
    "Playbook": "#23805d",
    "Reference": "#52736c",
    "Runbook": "#19704a",
}


def visible(root: Path, path: Path) -> bool:
    return not any(part.startswith(".") for part in path.relative_to(root).parts)


def normalize_list(value: object) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def concept_id(root: Path, path: Path) -> str:
    return path.relative_to(root).with_suffix("").as_posix()


def resolve_link(root: Path, source: Path, target: str) -> str | None:
    target = unquote(target).split("#", 1)[0].split("?", 1)[0]
    if not target.endswith(".md"):
        return None
    candidate = root / target.lstrip("/") if target.startswith("/") else source.parent / target
    try:
        relative = candidate.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    if relative.name in RESERVED or not candidate.is_file():
        return None
    return relative.with_suffix("").as_posix()


def extract_link_details(root: Path, source: Path, body: str) -> list[dict[str, str]]:
    """Extract concept relations and their prose context, ignoring code and images."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    prose = FENCED_BLOCK_RE.sub("", body)
    section = ""
    for line in prose.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if heading:
            section = heading.group(1).strip()
        for image_marker, label, raw in LINK_RE.findall(line):
            if image_marker:
                continue
            target = resolve_link(root, source, raw)
            if target and target not in seen and target != concept_id(root, source):
                seen.add(target)
                found.append({"target": target, "label": label.strip(), "section": section})
    return found


def extract_links(root: Path, source: Path, body: str) -> list[str]:
    """Extract target IDs for backward-compatible node relation lists."""
    return [link["target"] for link in extract_link_details(root, source, body)]


def _event_time(frontmatter: dict) -> str:
    candidates: list[str] = []
    generated = frontmatter.get("generated")
    if isinstance(generated, dict) and generated.get("at"):
        candidates.append(str(generated["at"]))
    if frontmatter.get("timestamp"):
        candidates.append(str(frontmatter["timestamp"]))
    for event in normalize_list(frontmatter.get("verified")):
        if isinstance(event, dict) and event.get("at"):
            candidates.append(str(event["at"]))
    return max(candidates, default="")


def _is_aging(value: str, today: date | datetime) -> bool:
    if not value:
        return False
    try:
        updated = datetime.fromisoformat(value[:10]).date()
    except ValueError:
        return False
    current_date = today.date() if isinstance(today, datetime) else today
    return (current_date - updated).days > 365


def _plain_markdown(value: str) -> str:
    value = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"[*_`]+", "", value)
    return re.sub(r"\s+", " ", value).strip()


def read_activity(root: Path) -> list[dict[str, str]]:
    """Read the optional OKF logs into a small human timeline."""
    events: list[dict[str, str]] = []
    for path in sorted(root.rglob("log.md")):
        if not visible(root, path):
            continue
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        current_date = ""
        for line in lines:
            heading = LOG_DATE_RE.match(line)
            if heading:
                current_date = heading.group(1)
                continue
            entry = LOG_ENTRY_RE.match(line)
            if not entry or not current_date:
                continue
            raw = entry.group(1)
            target = ""
            for image_marker, _label, href in LINK_RE.findall(raw):
                if not image_marker:
                    target = resolve_link(root, path, href) or ""
                    if target:
                        break
            kind_match = re.match(r"\*\*([^*]+)\*\*\s*:\s*(.*)", raw)
            kind = kind_match.group(1) if kind_match else "Update"
            message = kind_match.group(2) if kind_match else raw
            scope = path.parent.relative_to(root).as_posix()
            events.append({
                "date": current_date,
                "kind": kind,
                "message": _plain_markdown(message),
                "scope": scope if scope != "." else "Bundle",
                "target": target,
            })
    return sorted(events, key=lambda event: (event["date"], event["scope"], event["message"]), reverse=True)


def _item(message: str, node_by_path: dict[str, dict]) -> dict:
    path, separator, _ = message.partition(":")
    node = node_by_path.get(path) if separator else None
    return {
        "id": node["id"] if node else "",
        "path": path if separator else "",
        "message": message,
    }


def _health_report(root: Path, today: date | datetime, nodes: list[dict], edges: list[dict]) -> dict:
    errors, warnings = check_bundle(root, today)
    node_by_path = {node["path"]: node for node in nodes}
    degree = {node["id"]: 0 for node in nodes}
    for edge in edges:
        degree[edge["source"]] += 1
        degree[edge["target"]] += 1

    broken = [warning for warning in warnings if "link to missing concept" in warning]
    remaining = [warning for warning in warnings if warning not in broken]
    categories = [
        {
            "id": "conformance",
            "label": "Conformance errors",
            "severity": "error",
            "description": "Files that do not meet required OKF structure.",
            "items": [_item(message, node_by_path) for message in errors],
        },
        {
            "id": "broken-links",
            "label": "Broken concept links",
            "severity": "warning",
            "description": "Allowed by OKF, but unresolved for human navigation.",
            "items": [_item(message, node_by_path) for message in broken],
        },
        {
            "id": "stale",
            "label": "Stale knowledge",
            "severity": "warning",
            "description": "Concepts past their declared stale-after date.",
            "items": [
                {"id": node["id"], "path": node["path"], "message": f"{node['title']} — stale since {node['stale_after']}"}
                for node in nodes if node["stale"]
            ],
        },
        {
            "id": "review",
            "label": "Needs human review",
            "severity": "warning",
            "description": "Concepts with no human verification event.",
            "items": [
                {"id": node["id"], "path": node["path"], "message": f"{node['title']} — {node['trust'].replace('-', ' ')}"}
                for node in nodes if node["trust"] != "human-reviewed"
            ],
        },
        {
            "id": "aging",
            "label": "Aging or undated",
            "severity": "info",
            "description": "Concepts with no activity date or no activity in the last year.",
            "items": [
                {
                    "id": node["id"],
                    "path": node["path"],
                    "message": f"{node['title']} — {'last activity ' + node['updated_at'][:10] if node['updated_at'] else 'no activity date'}",
                }
                for node in nodes if not node["updated_at"] or node["aging"]
            ],
        },
        {
            "id": "orphans",
            "label": "Unconnected concepts",
            "severity": "info",
            "description": "Concepts with no incoming or outgoing relationships.",
            "items": [
                {"id": node["id"], "path": node["path"], "message": node["title"]}
                for node in nodes if degree[node["id"]] == 0
            ],
        },
        {
            "id": "guidance",
            "label": "Metadata guidance",
            "severity": "info",
            "description": "Additional recommendations from the OKF validator.",
            "items": [_item(message, node_by_path) for message in remaining],
        },
    ]
    return {
        "errors": len(errors),
        "warnings": len(warnings),
        "passed": not errors,
        "categories": categories,
    }


def read_bundle(root: Path, today: date | datetime) -> dict:
    nodes: list[dict] = []
    for path in sorted(root.rglob("*.md")):
        if path.name in RESERVED or not visible(root, path):
            continue
        try:
            content = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        frontmatter, body = parse_frontmatter(content)
        if not frontmatter or not frontmatter.get("type"):
            continue
        tags = normalize_list(frontmatter.get("tags"))
        generated = frontmatter.get("generated")
        verified = normalize_list(frontmatter.get("verified"))
        sources = normalize_list(frontmatter.get("sources"))
        deadline = stale_since(frontmatter, today)
        updated_at = _event_time(frontmatter)
        node_id = concept_id(root, path)
        link_details = extract_link_details(root, path, body)
        nodes.append(
            {
                "id": node_id,
                "path": path.relative_to(root).as_posix(),
                "type": str(frontmatter.get("type") or "Unknown"),
                "title": str(frontmatter.get("title") or path.stem.replace("-", " ").title()),
                "description": str(frontmatter.get("description") or ""),
                "resource": str(frontmatter.get("resource") or ""),
                "tags": [str(tag) for tag in tags],
                "status": str(frontmatter.get("status") or "stable").lower(),
                "extensions": {
                    str(key): value for key, value in frontmatter.items()
                    if key not in STANDARD_FRONTMATTER_KEYS
                },
                "generated": generated if isinstance(generated, dict) else {},
                "verified": [item for item in verified if isinstance(item, dict)],
                "sources": [item for item in sources if isinstance(item, dict)],
                "stale_after": str(frontmatter.get("stale_after") or ""),
                "stale": deadline is not None,
                "trust": trust_tier(frontmatter),
                "updated_at": updated_at,
                "aging": _is_aging(updated_at, today),
                "body": body.strip(),
                "word_count": len(WORD_RE.findall(FENCED_BLOCK_RE.sub("", body))),
                "section_count": len(HEADING_RE.findall(FENCED_BLOCK_RE.sub("", body))),
                "links": [link["target"] for link in link_details],
                "link_details": link_details,
                "computation": {
                    "runtime": str(frontmatter.get("runtime") or ""),
                    "parameters": [item for item in normalize_list(frontmatter.get("parameters")) if isinstance(item, dict)],
                    "path": str(frontmatter.get("computation") or ""),
                    "executor": frontmatter.get("executor") if isinstance(frontmatter.get("executor"), dict) else {},
                    "attester": frontmatter.get("attester") if isinstance(frontmatter.get("attester"), dict) else {},
                } if str(frontmatter.get("type", "")).lower() == "attested computation" else {},
            }
        )

    known = {node["id"] for node in nodes}
    node_types = {node["id"]: node["type"] for node in nodes}
    edges: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    for node in nodes:
        for detail in node["link_details"]:
            target = detail["target"]
            edge = (node["id"], target)
            if target in known and edge not in seen_edges:
                seen_edges.add(edge)
                edges.append(
                    {
                        "source": node["id"],
                        "target": target,
                        "label": detail["label"],
                        "section": detail["section"],
                        "kind": node_types[target].lower().replace(" ", "-"),
                    }
                )
    types = sorted({node["type"] for node in nodes})
    health = _health_report(root, today, nodes, edges)
    generated_on = today.isoformat()
    return {
        "nodes": nodes,
        "edges": edges,
        "types": types,
        "palette": PALETTE,
        "health": health,
        "activity": read_activity(root),
        "generated_on": generated_on,
    }


def safe_script_json(payload: dict) -> str:
    # JSON in a script element must not be able to terminate that element.
    return (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render(bundle: Path, output: Path, title: str, today: date | datetime) -> dict[str, int]:
    data = read_bundle(bundle, today)
    assets = Path(__file__).resolve().parent.parent / "assets"
    template = (assets / "okf_viewer.html").read_text(encoding="utf-8")
    rendered = template.replace("__OKF_TITLE__", html.escape(title)).replace("__OKF_DATA__", safe_script_json(data))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8")
    return {
        "concepts": len(data["nodes"]),
        "edges": len(data["edges"]),
        "errors": data["health"]["errors"],
        "warnings": data["health"]["warnings"],
        "bytes": len(rendered.encode("utf-8")),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bundle", type=Path, help="OKF bundle directory")
    parser.add_argument("--out", type=Path, help="output HTML path (default: <bundle>/viz.html)")
    parser.add_argument("--title", help="viewer title (default: bundle directory name)")
    parser.add_argument("--today", help="evaluate freshness on YYYY-MM-DD (default: today)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    bundle = args.bundle.expanduser().resolve()
    if not bundle.is_dir():
        print(f"error: bundle directory not found: {bundle}", file=sys.stderr)
        return 2
    try:
        today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).replace(microsecond=0)
    except ValueError:
        print(f"error: --today must be YYYY-MM-DD, got {args.today!r}", file=sys.stderr)
        return 2
    output = args.out.expanduser().resolve() if args.out else bundle / "viz.html"
    try:
        stats = render(bundle, output, args.title or bundle.name, today)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        f"wrote {output} — {stats['concepts']} concepts, {stats['edges']} relationships, "
        f"{stats['errors']} errors, {stats['warnings']} warnings, {stats['bytes']:,} bytes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
