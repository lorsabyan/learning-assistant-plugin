#!/usr/bin/env python3
"""Convenience CLI for the OKF plugin's repository and bundle tools."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent.parent / "skills" / "document-with-okf" / "scripts"
COMMANDS = {
    "document": ("document_repo.py", []),
    "validate": ("validate_okf.py", []),
    "report": ("validate_okf.py", ["--report"]),
    "index": ("generate_index.py", []),
    "visualize": ("visualize_okf.py", []),
}


def usage() -> str:
    return """Usage: python3 scripts/okf.py <command> [arguments]

Commands:
  document REPOSITORY [--out DIR]   create a draft OKF repository bundle
  validate BUNDLE [--strict]        validate OKF v0.2 conformance
  report BUNDLE                     report trust, status, and freshness
  index BUNDLE [--check|--rebuild]  generate or check progressive indexes
  visualize BUNDLE [--out FILE]     create a self-contained HTML explorer

Run any command with --help for its complete options.
"""


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in {"-h", "--help", "help"}:
        print(usage())
        return 0
    command = sys.argv[1]
    if command not in COMMANDS:
        print(f"error: unknown command {command!r}\n", file=sys.stderr)
        print(usage(), file=sys.stderr)
        return 2
    script, prefix = COMMANDS[command]
    proc = subprocess.run([sys.executable, str(SCRIPT_DIR / script), *prefix, *sys.argv[2:]], check=False)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
