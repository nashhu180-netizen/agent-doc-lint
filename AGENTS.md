# AGENTS.md

## Commands

- Run unit tests: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
- Run repository validator: `python3 scripts/validate_repo.py`
- Run CLI directly: `PYTHONPATH=src python3 -m agent_doc_lint.cli .`
- Run CLI with strict orphan gate: `PYTHONPATH=src python3 -m agent_doc_lint.cli . --strict-orphans`

## Scope and Boundaries

- Keep runtime dependencies strictly to the Python 3.11+ standard library (using `tomllib` for `.agent-doc-lint.toml`).
- Enforce only deterministic structural facts as `ERROR` diagnostics (UTF-8/BOM, balanced code fences, `SKILL.md` frontmatter, broken local links, missing repo-local inline paths, and missing `package.json`/`Makefile` commands).
- Emit repo graph orphan docs (`ADL006`) as `WARNING` by default, upgradable to `ERROR` via `--strict-orphans` or `.agent-doc-lint.toml`.
- Keep public data shapes immutable in `src/agent_doc_lint/models.py` and keep Markdown parsing single-pass via `ParsedDoc`.

## Verification Rules

- Run both `scripts/validate_repo.py` and the `unittest` suite before opening a PR.
- Add both a passing behavior test and a failing negative test for every new lint rule or config option.
