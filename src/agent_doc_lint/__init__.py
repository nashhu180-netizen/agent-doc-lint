"""Deterministic static linter for AI agent instruction documents."""

from agent_doc_lint.checks import lint_directory, lint_file, load_config
from agent_doc_lint.models import Diagnostic, LintConfig, LintReport, ParsedDoc, PathRef, Severity

__all__ = [
    "Diagnostic",
    "LintConfig",
    "LintReport",
    "ParsedDoc",
    "PathRef",
    "Severity",
    "lint_directory",
    "lint_file",
    "load_config",
]
