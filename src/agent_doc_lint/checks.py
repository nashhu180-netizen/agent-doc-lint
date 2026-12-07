"""Deterministic structural checks for Markdown agent documentation."""

from __future__ import annotations

import re
from collections import deque
from pathlib import Path

from agent_doc_lint.models import Diagnostic, LintReport, ParsedDoc, PathRef, Severity

_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_MD_LINK_RE = re.compile(r'!?\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
_CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
_LOCAL_PATH_RE = re.compile(
    r"^(?:\./)?([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.(?:md|py|sh|json|toml|ya?ml|ts|tsx|js|jsx|txt|cfg|ini))$"
)
_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "#")
_ENTRY_DOC_NAMES = {"README.md", "AGENTS.md", "CLAUDE.md", "SKILL.md"}


def _check_skill_frontmatter(rel_path: str, text: str) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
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

    end_idx = normalized.find("\n---\n", 4)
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

    fm = normalized[4:end_idx]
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


def _resolve_repo_path(
    file_path: Path,
    root: Path,
    raw_target: str,
    *,
    prefer_root: bool = False,
    allow_fallback: bool = False,
) -> tuple[Path | None, bool]:
    """Resolve a relative target and indicate whether it stays inside root."""
    clean = raw_target.split("#", 1)[0].split("?", 1)[0]
    if not clean:
        return None, True

    root_resolved = root.resolve()
    if allow_fallback:
        candidates = (
            [root_resolved / clean, file_path.parent / clean]
            if prefer_root
            else [file_path.parent / clean, root_resolved / clean]
        )
    else:
        candidates = [root_resolved / clean] if prefer_root else [file_path.parent / clean]

    for candidate in candidates:
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError:
            return None, False
        if resolved.exists():
            return resolved, True

    return candidates[0].resolve(), True


def parse_markdown_file(file_path: Path, root: Path, *, repo_top_dirs: set[str] | None = None) -> ParsedDoc:
    """Single-pass parser producing normalized path references and file-level diagnostics."""
    root_resolved = root.resolve()
    rel_path = file_path.resolve().relative_to(root_resolved).as_posix()
    raw = file_path.read_bytes()
    diagnostics: list[Diagnostic] = []
    refs: list[PathRef] = []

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
        return ParsedDoc(rel_path=rel_path, refs=(), diagnostics=tuple(diagnostics))

    if file_path.name == "SKILL.md":
        diagnostics.extend(_check_skill_frontmatter(rel_path, text))

    top_dirs = (
        repo_top_dirs
        if repo_top_dirs is not None
        else {p.name for p in root_resolved.iterdir() if p.is_dir() and p.name not in _SKIP_DIRS}
    )
    local_dirs = {
        p.name for p in file_path.parent.iterdir() if p.is_dir() and p.name not in _SKIP_DIRS
    }
    valid_prefixes = top_dirs | local_dirs

    fence_open: tuple[str, int, int] | None = None
    for lineno, line in enumerate(text.splitlines(), start=1):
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

        # Strip inline code spans before scanning Markdown links so literal syntax examples do not trigger ADL005.
        line_without_code = _CODE_SPAN_RE.sub("", line)
        for target in _MD_LINK_RE.findall(line_without_code):
            if target.startswith(_EXTERNAL_PREFIXES):
                continue
            resolved, in_root = _resolve_repo_path(file_path, root_resolved, target, prefer_root=False)
            if not in_root:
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
            if resolved is None:
                continue
            refs.append(PathRef(line=lineno, raw_target=target, kind="md_link"))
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

        # Strip markdown links before scanning inline code spans to avoid double-reporting.
        line_without_links = _MD_LINK_RE.sub("", line)
        for span in _CODE_SPAN_RE.findall(line_without_links):
            token = span.strip()
            match = _LOCAL_PATH_RE.match(token)
            if not match:
                continue
            normalized = match.group(1)
            first_segment = normalized.split("/", 1)[0]
            if first_segment not in valid_prefixes and not token.startswith("./"):
                continue
            prefer_root = first_segment not in local_dirs and not token.startswith("./")
            resolved, in_root = _resolve_repo_path(
                file_path, root_resolved, normalized, prefer_root=prefer_root, allow_fallback=True
            )
            if not in_root or resolved is None:
                continue
            refs.append(PathRef(line=lineno, raw_target=normalized, kind="code_span"))
            if not resolved.exists():
                diagnostics.append(
                    Diagnostic(
                        path=rel_path,
                        line=lineno,
                        rule_id="ADL007",
                        severity=Severity.ERROR,
                        message=f"Referenced local repository path does not exist: {token}",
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

    return ParsedDoc(rel_path=rel_path, refs=tuple(refs), diagnostics=tuple(diagnostics))


def _check_orphan_docs(root: Path, parsed_docs: tuple[ParsedDoc, ...]) -> list[Diagnostic]:
    """Flag non-entry Markdown files unreachable by BFS from repository entry docs."""
    root_resolved = root.resolve()
    known_docs = {doc.rel_path for doc in parsed_docs}
    entry_docs = {
        doc.rel_path
        for doc in parsed_docs
        if Path(doc.rel_path).name in _ENTRY_DOC_NAMES
        and (Path(doc.rel_path).parent == Path(".") or Path(doc.rel_path).name == "SKILL.md")
    }
    if not entry_docs:
        return []

    adjacency: dict[str, set[str]] = {rel: set() for rel in known_docs}
    for doc in parsed_docs:
        src_path = root_resolved / doc.rel_path
        for ref in doc.refs:
            is_code = ref.kind == "code_span"
            resolved, in_root = _resolve_repo_path(
                src_path, root_resolved, ref.raw_target, prefer_root=False, allow_fallback=is_code
            )
            if not in_root or resolved is None or not resolved.exists() or not resolved.is_file():
                continue
            target_rel = resolved.relative_to(root_resolved).as_posix()
            if target_rel in known_docs:
                adjacency[doc.rel_path].add(target_rel)

    visited = set(entry_docs)
    queue: deque[str] = deque(sorted(entry_docs))
    while queue:
        current = queue.popleft()
        for neighbor in sorted(adjacency.get(current, ())):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    orphans = sorted(known_docs - visited)
    return [
        Diagnostic(
            path=orphan,
            line=1,
            rule_id="ADL006",
            severity=Severity.WARNING,
            message="Orphan Markdown document is not reachable from any entry doc (README.md, AGENTS.md, CLAUDE.md, SKILL.md).",
        )
        for orphan in orphans
    ]


def lint_file(file_path: Path, root: Path) -> list[Diagnostic]:
    """Run all deterministic file-level structural checks on a single Markdown file."""
    return list(parse_markdown_file(file_path, root).diagnostics)


def lint_directory(root: Path) -> LintReport:
    """Discover and lint all Markdown files under root, including repo graph reachability."""
    root_resolved = root.resolve()
    md_files: list[Path] = []
    for path in sorted(root_resolved.rglob("*.md")):
        if any(part in _SKIP_DIRS for part in path.relative_to(root_resolved).parts):
            continue
        if path.is_file() and not path.is_symlink():
            md_files.append(path)

    repo_top_dirs = {
        p.name for p in root_resolved.iterdir() if p.is_dir() and p.name not in _SKIP_DIRS
    }
    parsed_docs = tuple(
        parse_markdown_file(md_file, root_resolved, repo_top_dirs=repo_top_dirs)
        for md_file in md_files
    )

    all_diagnostics: list[Diagnostic] = []
    for doc in parsed_docs:
        all_diagnostics.extend(doc.diagnostics)
    all_diagnostics.extend(_check_orphan_docs(root_resolved, parsed_docs))

    all_diagnostics.sort(key=lambda d: (d.path, d.line, d.rule_id, d.message))
    return LintReport(files_checked=len(md_files), diagnostics=tuple(all_diagnostics))
