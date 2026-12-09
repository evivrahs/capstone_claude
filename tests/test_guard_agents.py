"""Tests for the phase-agent guardrail hook (.claude/hooks/guard_agents.py)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "guard_agents.py"
sys.path.insert(0, str(HOOK.parent))

from guard_agents import git_subcommands  # noqa: E402

REQ_DOC = "docs/sdlc/SHOP-1/01-requirements/requirements.md"


class GitSubcommandTests(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(git_subcommands('git -C "a b" status --short && git log -1'), ["status", "log"])
        self.assertEqual(git_subcommands("cd x; git commit -m hi"), ["commit"])
        self.assertEqual(git_subcommands("python scripts/read_story.py x.docx"), [])
        self.assertEqual(git_subcommands('bash -c "git add ."'), ["add"])


class HookTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".claude").mkdir()
        shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", self.root / ".claude")

    def tearDown(self):
        self._tmp.cleanup()

    def run_hook(self, tool, tool_input, agent="requirements-analyst"):
        payload = {"tool_name": tool, "tool_input": tool_input}
        if agent:
            payload["agent_type"] = agent
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return subprocess.run(
            [sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
            capture_output=True, env=env,
        )

    def path(self, rel):
        return str(self.root / rel)

    def test_main_conversation_is_not_restricted(self):
        self.assertEqual(self.run_hook("Bash", {"command": "git commit -m x"}, agent=None).returncode, 0)
        self.assertEqual(self.run_hook("Bash", {"command": "git commit -m x"}, agent="Explore").returncode, 0)

    def test_git_commands(self):
        self.assertEqual(self.run_hook("Bash", {"command": "git status --short"}).returncode, 0)
        result = self.run_hook("Bash", {"command": "git add . && git commit -m x"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("git add, git commit", result.stderr)
        log = self.root / ".claude" / "logs" / "tool-usage.jsonl"
        entry = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(entry["agent_type"], "requirements-analyst")
        self.assertIn("guard_agents: requirements-analyst may run only read-only git", entry["blocked"])
        self.assertEqual(entry["target"], "git add")
        self.assertEqual(self.run_hook("PowerShell", {"command": "git switch -c sdlc/X"}).returncode, 2)

    def test_git_branch_only_when_reading(self):
        for cmd in ("git branch --show-current", "git branch", "git branch -a -vv", "git branch --list"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_hook("Bash", {"command": cmd}).returncode, 0)
        for cmd in ("git branch sdlc/X", "git branch -D main", "git branch -m old new", "git branch --list && git branch x"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_hook("Bash", {"command": cmd}).returncode, 2)

    def test_writes_limited_to_phase_folder(self):
        draft = "---\nstatus: Draft\napproved_by: null\ntools_used: []\n---\n# R\n"
        ok = self.run_hook("Write", {"file_path": self.path(REQ_DOC), "content": draft})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        src = self.path("docs/sdlc/SHOP-1/01-requirements/source/story.md")
        self.assertEqual(self.run_hook("Write", {"file_path": src, "content": "x"}).returncode, 0)
        for rel in ("docs/sdlc/SHOP-1/02-architecture/architecture.md", "README.md", ".claude/settings.json", "shop/app.py"):
            with self.subTest(rel=rel):
                result = self.run_hook("Edit", {"file_path": self.path(rel), "new_string": "x"})
                self.assertEqual(result.returncode, 2)
                self.assertIn("may write only inside", result.stderr)

    def test_architect_stays_in_its_folder(self):
        # A draft made from the template must pass: the template has no approval in it.
        template = (REPO / ".claude" / "skills" / "architecture" / "template.md").read_text(encoding="utf-8")
        doc = self.path("docs/sdlc/SHOP-1/02-architecture/architecture.md")
        ok = self.run_hook("Write", {"file_path": doc, "content": template}, agent="architect")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        diagram = self.path("docs/sdlc/SHOP-1/02-architecture/flows.mmd")
        self.assertEqual(self.run_hook("Write", {"file_path": diagram, "content": "x"}, agent="architect").returncode, 0)
        # The approved requirements, the reports and the code are not the architect's to change.
        for rel in (REQ_DOC, "docs/sdlc/SHOP-1/reports/02-architecture.md", "shop/app.py"):
            with self.subTest(rel=rel):
                result = self.run_hook("Edit", {"file_path": self.path(rel), "new_string": "x"}, agent="architect")
                self.assertEqual(result.returncode, 2)
                self.assertIn("architect may write only inside docs/sdlc/<STORY-ID>/02-architecture/", result.stderr)

    def test_design_reviewer_writes_only_its_review(self):
        template = (REPO / ".claude" / "skills" / "design-review" / "template.md").read_text(encoding="utf-8")
        review = self.path("docs/sdlc/SHOP-1/03-design-review/design-review.md")
        ok = self.run_hook("Write", {"file_path": review, "content": template}, agent="design-reviewer")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        # It reviews the architecture but may never change it.
        arch = self.path("docs/sdlc/SHOP-1/02-architecture/architecture.md")
        result = self.run_hook("Edit", {"file_path": arch, "new_string": "x"}, agent="design-reviewer")
        self.assertEqual(result.returncode, 2)
        self.assertIn("design-reviewer may write only inside docs/sdlc/<STORY-ID>/03-design-review/", result.stderr)

    def test_implementer_may_also_write_code(self):
        for rel in ("shop/app/main.py", "docs/sdlc/SHOP-1/05-implementation/implementation.md"):
            with self.subTest(rel=rel):
                result = self.run_hook("Write", {"file_path": self.path(rel), "content": "x"}, agent="implementer")
                self.assertEqual(result.returncode, 0, result.stderr)
        result = self.run_hook("Write", {"file_path": self.path("scripts/x.py"), "content": "x"}, agent="implementer")
        self.assertEqual(result.returncode, 2)

    def test_approval_fields_blocked(self):
        for text in (
            "---\nstatus: Approved\n---\n",
            "approved_by: Pat",
            "approved_on: 2026-12-08",
            "tools_used:\n  - by: x\n",
        ):
            with self.subTest(text=text):
                result = self.run_hook("Edit", {"file_path": self.path(REQ_DOC), "new_string": text})
                self.assertEqual(result.returncode, 2)
                self.assertIn("may not record an approval", result.stderr)
        self.assertEqual(
            self.run_hook("Edit", {"file_path": self.path(REQ_DOC), "new_string": "status: Draft"}).returncode, 0
        )


if __name__ == "__main__":
    unittest.main()
