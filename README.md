# agent-doc-lint

Deterministic static linter for AI agent instruction documents (`AGENTS.md`, `SKILL.md`, and Markdown playbooks).

## Design Boundary

`agent-doc-lint` checks mechanical, verifiable facts rather than subjective prose quality:

- `ADL001` (`error`): Valid UTF-8 without BOM
- `ADL002` (`error`): Balanced fenced code blocks
- `ADL003` (`error`): Required `SKILL.md` YAML frontmatter delimiters
- `ADL004` (`error`): Required `name` and `description` fields in `SKILL.md` frontmatter
- `ADL005` (`error`): Valid relative links that resolve inside the repository root
- `ADL006` (`warning`, or `error` with `--strict-orphans`): Orphan Markdown documents unreachable via BFS from entry docs (`README.md`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`)
- `ADL007` (`error`): Inline code-span local repository paths (matching an existing top-level/local directory or `./`) that do not exist on disk
- `ADL008` (`error`): Documented `npm`/`pnpm`/`yarn run <script>` or `make <target>` commands not defined in `package.json` or `Makefile`

## Quick Start

Requires Python 3.11+ with zero third-party dependencies.

```bash
PYTHONPATH=src python3 -m agent_doc_lint.cli .
PYTHONPATH=src python3 -m agent_doc_lint.cli . --strict-orphans --json
```

## Configuration (`.agent-doc-lint.toml`)

Optional repository-root config file:

```toml
strict_orphans = false
ignore_paths = ["docs/archive/*"]
disabled_rules = []
```

## Verification

```bash
python3 scripts/validate_repo.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

See [AGENTS.md](AGENTS.md) for contributor invariants and [LICENSE](LICENSE) for MIT licensing.
