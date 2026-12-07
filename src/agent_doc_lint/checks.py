"""Deterministic structural checks for Markdown agent documentation."""

from __future__ import annotations

import re
from pathlib import Path

from agent_doc_lint.models import Diagnostic, LintReport, Severity

_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_MD_LINK_RE = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#")


def _check_skill_frontmatter(rel_path: str, text: str) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    if not text.startswith("---\n"):
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL003",
                severity=Severity.ERROR,
                message="SKILL.md must begin with YAML frontmatter delimited by '---'.",
            )
        )
        return diagnostics

    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL003",
                severity=Severity.ERROR,
                message="SKILL.md frontmatter is missing a closing '---' delimiter.",
            )
        )
        return diagnostics

    fm = text[4:end_idx]
    if not re.search(r"^name:\s*\S+", fm, re.MULTILINE):
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL004",
                severity=Severity.ERROR,
                message="SKILL.md frontmatter is missing required 'name' field.",
            )
        )
    if not re.search(r"^description:\s*\S+", fm, re.MULTILINE):
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL004",
                severity=Severity.ERROR,
                message="SKILL.md frontmatter is missing required 'description' field.",
            )
        )
    return diagnostics


def lint_file(file_path: Path, root: Path) -> list[Diagnostic]:
    """Run all deterministic structural checks on a single Markdown file."""
    rel_path = str(file_path.relative_to(root))
    raw = file_path.read_bytes()
    diagnostics: list[Diagnostic] = []

    if raw.startswith(b"\xef\xbb\xbf"):
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL001",
                severity=Severity.ERROR,
                message="File contains a UTF-8 BOM; save as UTF-8 without BOM.",
            )
        )
        raw = raw[3:]

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=1,
                rule_id="ADL001",
                severity=Severity.ERROR,
                message=f"File is not valid UTF-8: {exc.reason}.",
            )
        )
        return diagnostics

    if file_path.name == "SKILL.md":
        diagnostics.extend(_check_skill_frontmatter(rel_path, text))

    fence_open: tuple[str, int, int] | None = None
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker, rest = fence_match.group(1), fence_match.group(2).strip()
            if fence_open is None:
                fence_open = (marker[0], len(marker), lineno)
            elif marker[0] == fence_open[0] and len(marker) >= fence_open[1] and rest == "":
                fence_open = None
            continue

        if fence_open is not None:
            continue

        for target in _MD_LINK_RE.findall(line):
            if target.startswith(_EXTERNAL_PREFIXES):
                continue
            target_path = target.split("#", 1)[0].split("?", 1)[0]
            if not target_path:
                continue
            resolved = (file_path.parent / target_path).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                diagnostics.append(
                    Diagnostic(
                        path=rel_path,
                        line=lineno,
                        rule_id="ADL005",
                        severity=Severity.ERROR,
                        message=f"Relative link escapes repository root: {target}",
                    )
                )
                continue
            if not resolved.exists():
                diagnostics.append(
                    Diagnostic(
                        path=rel_path,
                        line=lineno,
                        rule_id="ADL005",
                        severity=Severity.ERROR,
                        message=f"Broken relative link target: {target}",
                    )
                )

    if fence_open is not None:
        diagnostics.append(
            Diagnostic(
                path=rel_path,
                line=fence_open[2],
                rule_id="ADL002",
                severity=Severity.ERROR,
                message="Unclosed fenced code block.",
            )
        )

    return diagnostics


def lint_directory(root: Path) -> LintReport:
    """Discover and lint all Markdown files under root."""
    root = root.resolve()
    md_files: list[Path] = []
    for path in sorted(root.rglob("*.md")):
        if any(part in _SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and not path.is_symlink():
            md_files.append(path)

    all_diagnostics: list[Diagnostic] = []
    for md_file in md_files:
        all_diagnostics.extend(lint_file(md_file, root))

    all_diagnostics.sort(key=lambda d: (d.path, d.line, d.rule_id, d.message))
    return LintReport(files_checked=len(md_files), diagnostics=tuple(all_diagnostics))
