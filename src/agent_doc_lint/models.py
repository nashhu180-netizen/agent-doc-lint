"""Core immutable data shapes for agent-doc-lint."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class LintConfig:
    strict_orphans: bool = False
    ignore_paths: tuple[str, ...] = ()
    disabled_rules: tuple[str, ...] = ()


@dataclass(frozen=True)
class PathRef:
    line: int
    raw_target: str
    kind: str  # "md_link" | "code_span"


@dataclass(frozen=True)
class CommandRef:
    line: int
    tool: str  # "npm" | "make"
    target: str
    raw_command: str


@dataclass(frozen=True)
class Diagnostic:
    path: str
    line: int
    rule_id: str
    severity: Severity
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "line": self.line,
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
        }

    def format_line(self) -> str:
        return f"{self.path}:{self.line} [{self.severity.value.upper()}] {self.rule_id}: {self.message}"


@dataclass(frozen=True)
class ParsedDoc:
    rel_path: str
    refs: tuple[PathRef, ...]
    command_refs: tuple[CommandRef, ...]
    diagnostics: tuple[Diagnostic, ...]


@dataclass(frozen=True)
class LintReport:
    files_checked: int
    diagnostics: tuple[Diagnostic, ...]

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity is Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity is Severity.WARNING)

    @property
    def ok(self) -> bool:
        return self.error_count == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "files_checked": self.files_checked,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "ok": self.ok,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }
