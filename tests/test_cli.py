"""Behavior tests for agent-doc-lint checks and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agent_doc_lint.cli import main


class AgentDocLintBehaviorTests(unittest.TestCase):
    def test_valid_docs_and_transitive_graph_pass_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "scripts").mkdir()
            (root / "scripts" / "check.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "docs" / "leaf.md").write_text("# Leaf\n\nReached transitively.\n", encoding="utf-8")
            (root / "docs" / "guide.md").write_text(
                "# Guide\n\nSee [Leaf](leaf.md) and run `scripts/check.py`.\n",
                encoding="utf-8",
            )
            (root / "AGENTS.md").write_text(
                "# Agents\n\nSee [Guide](docs/guide.md).\n\n```bash\necho ok\n```\n",
                encoding="utf-8",
            )
            (root / "SKILL.md").write_text(
                "---\nname: sample\ndescription: Sample skill.\n---\n# Sample\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["files_checked"], 4)
            self.assertEqual(payload["error_count"], 0)
            self.assertEqual(payload["warning_count"], 0)

    def test_broken_inputs_fail_loudly_with_rule_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts" / "real.py").write_text("pass\n", encoding="utf-8")
            (root / "AGENTS.md").write_text(
                "# Agents\n\nBroken [link](docs/missing.md) and missing `scripts/ghost.py`.\n\n```python\nprint(1)\n",
                encoding="utf-8",
            )
            (root / "SKILL.md").write_text("# Missing Frontmatter\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertFalse(payload["ok"])
            rule_ids = {item["rule_id"] for item in payload["diagnostics"]}
            self.assertIn("ADL002", rule_ids)
            self.assertIn("ADL003", rule_ids)
            self.assertIn("ADL005", rule_ids)
            self.assertIn("ADL007", rule_ids)

    def test_orphan_markdown_doc_emits_warning_without_breaking_ci(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "linked.md").write_text("# Linked\n", encoding="utf-8")
            (root / "docs" / "orphan.md").write_text("# Orphan\n", encoding="utf-8")
            (root / "README.md").write_text("# Root\n\nSee `docs/linked.md`.\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["warning_count"], 1)
            diag = payload["diagnostics"][0]
            self.assertEqual(diag["rule_id"], "ADL006")
            self.assertEqual(diag["path"], "docs/orphan.md")
            self.assertEqual(diag["severity"], "warning")

    def test_non_repo_example_paths_do_not_trigger_false_positive_adl007(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Root\n\nExample path `nonexistent_dir/example.py` should not trigger ADL007.\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["error_count"], 0)

    def test_markdown_link_inside_inline_code_span_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Doc\n\nExample syntax: `[Guide](docs/missing.md)`.\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["error_count"], 0)

    def test_crlf_skill_frontmatter_passes_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SKILL.md").write_bytes(
                b"---\r\nname: win-skill\r\ndescription: Valid skill.\r\n---\r\n# Body\r\n"
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["error_count"], 0)

    def test_nested_skill_directory_resolves_local_references_for_adl006_and_adl007(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills" / "pstack" / "references").mkdir(parents=True)
            (root / "skills" / "pstack" / "references" / "guide.md").write_text("# Guide\n", encoding="utf-8")
            (root / "skills" / "pstack" / "SKILL.md").write_text(
                "---\nname: pstack\ndescription: Nested skill.\n---\n# pstack\n\n"
                "Read `references/guide.md` and `references/ghost.md`.\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([str(root), "--json"])

            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["warning_count"], 0)
            self.assertEqual(payload["error_count"], 1)
            self.assertEqual(payload["diagnostics"][0]["rule_id"], "ADL007")
            self.assertIn("references/ghost.md", payload["diagnostics"][0]["message"])


if __name__ == "__main__":
    unittest.main()
