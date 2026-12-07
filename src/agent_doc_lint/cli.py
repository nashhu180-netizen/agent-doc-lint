"""Command-line interface for agent-doc-lint."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_doc_lint.checks import lint_directory, load_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-doc-lint",
        description="Deterministic static linter for AI agent instruction documents.",
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Repository or directory path to scan (default: current directory).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )
    parser.add_argument(
        "--strict-orphans",
        action="store_true",
        help="Treat unreachable orphan Markdown files (ADL006) as errors instead of warnings.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target = Path(args.target)
    if not target.exists() or not target.is_dir():
        print(f"error: target directory does not exist: {target}", file=sys.stderr)
        return 2

    try:
        config = load_config(target, strict_orphans_override=args.strict_orphans)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = lint_directory(target, config=config)
    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        for diag in report.diagnostics:
            print(diag.format_line())
        status = "PASS" if report.ok else "FAIL"
        print(
            f"{status}: checked {report.files_checked} file(s), "
            f"{report.error_count} error(s), {report.warning_count} warning(s)."
        )
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
