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
    def test_valid_docs_pass_with_zero_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "guide.md").write_text("# Guide\n\nAll good.\n", encoding="utf-8")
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
            self.assertEqual(payload["files_checked"], 3)
            self.assertEqual(payload["error_count"], 0)

    def test_broken_inputs_fail_loudly_with_rule_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text(
                "# Agents\n\nBroken [link](docs/missing.md).\n\n```python\nprint(1)\n",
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


if __name__ == "__main__":
    unittest.main()
