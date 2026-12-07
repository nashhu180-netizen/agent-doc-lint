# AGENTS.md

## Commands

- Run unit tests: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
- Run repository validator: `python3 scripts/validate_repo.py`
- Run CLI directly: `PYTHONPATH=src python3 -m agent_doc_lint.cli .`

## Scope and Boundaries

- Keep runtime dependencies strictly to the Python 3.11+ standard library.
- Enforce only deterministic structural facts as `ERROR` diagnostics (broken local links, unclosed code fences, invalid UTF-8/BOM, invalid `SKILL.md` frontmatter).
- Do not add speculative semantic prose rules as hard CI failures.
- Keep public data shapes immutable in `src/agent_doc_lint/models.py`.

## Verification Rules

- Run both `scripts/validate_repo.py` and the `unittest` suite before opening a PR.
- Add both a passing behavior test and a failing negative test for every new lint rule.
