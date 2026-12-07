"""Deterministic repository self-check (dogfoods agent-doc-lint)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agent_doc_lint.checks import lint_directory  # noqa: E402

REQUIRED_FILES = (
    "AGENTS.md",
    "README.md",
    "LICENSE",
    "pyproject.toml",
    "scripts/validate_repo.py",
    "src/agent_doc_lint/cli.py",
    "tests/test_cli.py",
)


def main() -> int:
    missing = [rel for rel in REQUIRED_FILES if not (ROOT / rel).is_file()]
    if missing:
        print(f"FAIL: missing required repository files: {', '.join(missing)}")
        return 1

    report = lint_directory(ROOT)
    for diag in report.diagnostics:
        print(diag.format_line())

    if not report.ok:
        print(f"FAIL: dogfood lint found {report.error_count} error(s).")
        return 1

    print(
        f"PASS: repository structure valid; dogfooded {report.files_checked} Markdown file(s) with 0 errors."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
