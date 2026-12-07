"""Deterministic static linter for AI agent instruction documents."""

from agent_doc_lint.checks import lint_directory, lint_file
from agent_doc_lint.models import Diagnostic, LintReport, Severity

__all__ = [
    "Diagnostic",
    "LintReport",
    "Severity",
    "lint_directory",
    "lint_file",
]
