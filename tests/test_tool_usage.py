"""Tests for the tool-logging hook and scripts/tool_usage.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "log_tool_use.py"
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(HOOK.parent))

from log_tool_use import target_for  # noqa: E402
from tool_usage import load, summarise, to_yaml  # noqa: E402


class TargetTests(unittest.TestCase):
    root = Path("/repo")

    def test_shell_keeps_two_words_only(self):
        cmd = 'curl -H "Authorization: Bearer SECRET" https://x'
        self.assertEqual(target_for("Bash", {"command": cmd}, self.root), "curl -H")
        self.assertNotIn("SECRET", target_for("Bash", {"command": cmd}, self.root))
        self.assertEqual(
            target_for("PowerShell", {"command": "python scripts/read_story.py a.docx"}, self.root),
            "python scripts/read_story.py",
        )

    def test_shell_skips_directory_changes(self):
        cmd = 'cd "C:/my repo" && python scripts/tool_usage.py start'
        self.assertEqual(target_for("Bash", {"command": cmd}, self.root), "python scripts/tool_usage.py")
        self.assertEqual(target_for("PowerShell", {"command": "Set-Location x; git status"}, self.root), "git status")
        self.assertEqual(target_for("Bash", {"command": "cd x"}, self.root), "")

    def test_git_global_options_skipped(self):
        cmd = 'git -C "C:/a b" -c core.x=1 --no-pager status --short'
        self.assertEqual(target_for("Bash", {"command": cmd}, self.root), "git status")

    def test_other_tools(self):
        self.assertEqual(target_for("Grep", {"pattern": "FR-\\d+"}, self.root), "FR-\\d+")
        self.assertEqual(target_for("AskUserQuestion", {"questions": [1, 2]}, self.root), "2 question(s)")
        self.assertEqual(target_for("Skill", {"skill": "requirements"}, self.root), "requirements")
        self.assertEqual(target_for("TodoWrite", {}, self.root), "")


class HookAndSummaryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.log = self.root / ".claude" / "logs" / "tool-usage.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def call_hook(self, payload):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return subprocess.run(
            [sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
            capture_output=True, env=env,
        )

    def test_hook_appends_entries_and_never_fails(self):
        doc = str(self.root / "docs" / "x.md")
        self.assertEqual(self.call_hook({"session_id": "s1", "tool_name": "Write",
                                         "tool_input": {"file_path": doc}}).returncode, 0)
        self.assertEqual(self.call_hook("not a dict").returncode, 0)
        entries = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["tool"], "Write")
        self.assertEqual(entries[0]["target"], "docs/x.md")

    def write_log(self, rows):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("".join(json.dumps(r) + "\n" for r in rows) + "garbage\n")

    def test_summary_filters_time_and_session(self):
        self.write_log([
            {"ts": "2026-12-08T09:59:59+00:00", "session": "s1", "tool": "Read", "target": "old"},
            {"ts": "2026-12-08T10:00:00+00:00", "session": "s1", "tool": "Bash", "target": "python scripts/tool_usage.py"},
            {"ts": "2026-12-08T10:00:05+00:00", "session": "s2", "tool": "Grep", "target": "other session"},
            {"ts": "2026-12-08T10:01:00+00:00", "session": "s1", "tool": "Bash", "target": "python scripts/read_story.py"},
            {"ts": "2026-12-08T10:02:00+00:00", "session": "s1", "tool": "AskUserQuestion", "target": "4 question(s)"},
            {"ts": "2026-12-08T10:03:00+00:00", "session": "s1", "tool": "Write", "target": "docs/r.md",
             "agent_type": "requirements-analyst", "agent_id": "a1"},
        ])
        entries = load(self.log, "2026-12-08T10:00:00+00:00")
        self.assertEqual([e["tool"] for e in entries], ["Bash", "Bash", "AskUserQuestion", "Write"])
        yaml = to_yaml(summarise(entries))
        self.assertIn('tools_used_source: "tool-usage log"', yaml)
        self.assertIn("  - by: orchestrator\n    tool: Bash\n    calls: 2\n", yaml)
        self.assertIn("  - by: requirements-analyst\n    tool: Write\n    calls: 1\n", yaml)
        self.assertIn('used_for: "python scripts/tool_usage.py, python scripts/read_story.py"', yaml)
        self.assertNotIn("Grep", yaml)
        self.assertNotIn("Read", yaml.replace("read_story", ""))

    def test_summary_cli_errors_without_log(self):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "tool_usage.py"), "summary",
             "--since", "2026-12-08T10:00:00+00:00", "--log", str(self.log)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("no tool calls logged", result.stderr)


if __name__ == "__main__":
    unittest.main()
