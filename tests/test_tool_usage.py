"""Tests for the tool-logging hook and scripts/tool_usage.py."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "log_tool_use.py"
SCRIPT = REPO / "scripts" / "tool_usage.py"
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(HOOK.parent))

from log_tool_use import target_for  # noqa: E402
from tool_usage import phase_window, read_log, summarise, to_yaml  # noqa: E402

DOC = "docs/sdlc/SHOP-1/01-requirements/requirements.md"
REPORT = "docs/sdlc/SHOP-1/reports/01-requirements.md"
OVERVIEW = "docs/sdlc/SHOP-1/reports/README.md"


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


class RepoTestCase(unittest.TestCase):
    """A temporary project with the real pipeline config."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".claude").mkdir()
        shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", self.root / ".claude")
        self.log = self.root / ".claude" / "logs" / "tool-usage.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def hook(self, tool, tool_input=None, session="s1", agent=None):
        payload = {"session_id": session, "tool_name": tool, "tool_input": tool_input or {}}
        if agent:
            payload.update(agent_type=agent, agent_id=f"id-{agent}")
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
                              capture_output=True, env=env)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), *args],
                              capture_output=True, text=True)

    def start(self, session="s1", story="SHOP-1", phase="requirements"):
        """What the orchestrator does: run `start`, which the hook then logs."""
        args = ["start", "--phase", phase] + (["--story", story] if story else [])
        self.assertEqual(self.cli(*args).returncode, 0)
        self.hook("Bash", {"command": "python scripts/tool_usage.py start"}, session=session)

    def entries(self):
        return read_log(self.log)

    def write_doc(self, status="Draft", version="1.0"):
        path = self.root / DOC
        path.parent.mkdir(parents=True, exist_ok=True)
        approved = "approved_by: Vivek Sharma\napproved_on: 2026-12-09\n" if status == "Approved" else ""
        path.write_text(f"---\nstory_id: SHOP-1\nstatus: {status}\nversion: \"{version}\"\n{approved}---\n# R\n",
                        encoding="utf-8")


class HookTests(RepoTestCase):
    def test_appends_entries_and_never_fails(self):
        self.assertEqual(self.hook("Write", {"file_path": str(self.root / "docs" / "x.md")}).returncode, 0)
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        bad = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True, env=env)
        self.assertEqual(bad.returncode, 0)
        self.hook("SubagentHandback")
        [entry] = self.entries()
        self.assertEqual((entry["tool"], entry["target"]), ("Write", "docs/x.md"))
        self.assertNotIn("phase", entry)

    def test_calls_tagged_while_phase_runs(self):
        self.start()
        self.hook("Read", {"file_path": str(self.root / "a.md")}, agent="requirements-analyst")
        self.hook("Grep", {"pattern": "x"}, session="other")  # another conversation
        start, read, grep = self.entries()
        self.assertEqual((start["story"], start["phase"]), ("SHOP-1", "requirements"))
        self.assertEqual(read["run"], start["run"])
        self.assertEqual(read["agent_type"], "requirements-analyst")
        self.assertNotIn("phase", grep)

    def test_story_added_later_keeps_the_run(self):
        self.start(story=None)
        self.start(story="SHOP-1")
        first, second = self.entries()
        self.assertNotIn("story", first)
        self.assertEqual(second["story"], "SHOP-1")
        self.assertEqual(first["run"], second["run"])
        calls, _ = phase_window(self.entries(), "SHOP-1", "requirements")
        self.assertEqual(len(calls), 2)


class WindowAndSummaryTests(RepoTestCase):
    def test_window_spans_conversations_and_splits_versions(self):
        self.start(session="s1")
        self.hook("Write", {"file_path": str(self.root / DOC)}, session="s1", agent="requirements-analyst")
        self.start(session="s2")  # resumed the next day
        self.hook("AskUserQuestion", {"questions": [1, 2, 3]}, session="s2")
        self.write_doc("Approved", "1.0")
        self.assertEqual(self.cli("finish", "--story", "SHOP-1", "--phase", "requirements").returncode, 0)
        self.hook("Read", {"file_path": "x"}, session="s2")  # after finish: not tagged
        self.start(session="s3")  # version 1.1
        self.hook("Edit", {"file_path": str(self.root / DOC)}, session="s3", agent="requirements-analyst")

        v10, event = phase_window(self.entries(), "SHOP-1", "requirements", "1.0")
        self.assertEqual([e["tool"] for e in v10], ["Bash", "Write", "Bash", "AskUserQuestion"])
        self.assertEqual(event["approved_by"], "Vivek Sharma")
        current, event = phase_window(self.entries(), "SHOP-1", "requirements")
        self.assertEqual([e["tool"] for e in current], ["Bash", "Edit"])
        self.assertIsNone(event)
        self.assertEqual(phase_window(self.entries(), "SHOP-2", "requirements")[0], [])

    def test_summary_yaml_skips_blocked_calls(self):
        entries = [
            {"ts": "2026-12-08T10:00:00+00:00", "tool": "Bash", "target": "python scripts/tool_usage.py"},
            {"ts": "2026-12-08T10:01:00+00:00", "tool": "Bash", "target": "python scripts/read_story.py"},
            {"ts": "2026-12-08T10:03:00+00:00", "tool": "Write", "target": "docs/r.md",
             "agent_type": "requirements-analyst"},
            {"ts": "2026-12-08T10:04:00+00:00", "tool": "Bash", "target": "git commit",
             "agent_type": "requirements-analyst", "blocked": "guard_agents: no"},
        ]
        yaml = to_yaml(summarise(entries))
        self.assertIn('tools_used_source: "tool-usage log"', yaml)
        self.assertIn("  - by: orchestrator\n    tool: Bash\n    calls: 2\n", yaml)
        self.assertIn("  - by: requirements-analyst\n    tool: Write\n    calls: 1\n", yaml)
        self.assertIn('used_for: "python scripts/tool_usage.py, python scripts/read_story.py"', yaml)
        self.assertNotIn("git commit", yaml)

    def test_summary_cli(self):
        result = self.cli("summary", "--story", "SHOP-1", "--phase", "requirements")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no tool calls logged", result.stderr)
        self.start()
        result = self.cli("summary", "--story", "SHOP-1", "--phase", "requirements")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("  - by: orchestrator\n    tool: Bash\n    calls: 1\n", result.stdout)
        self.assertEqual(self.cli("start", "--phase", "nonsense").returncode, 1)


class ReportTests(RepoTestCase):
    def run_phase(self, session, version, blocked=False):
        self.start(session=session)
        self.hook("Agent", {"subagent_type": "requirements-analyst"}, session=session)
        self.hook("Write", {"file_path": str(self.root / DOC)}, session=session, agent="requirements-analyst")
        if blocked:
            env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
            payload = {"session_id": session, "tool_name": "Bash", "agent_type": "requirements-analyst",
                       "tool_input": {"command": "git commit -m x"}}
            subprocess.run([sys.executable, str(REPO / ".claude" / "hooks" / "guard_agents.py")],
                           input=json.dumps(payload), text=True, capture_output=True, env=env)
        self.hook("AskUserQuestion", {"questions": [1, 2]}, session=session)
        self.write_doc("Approved", version)
        return self.cli("finish", "--story", "SHOP-1", "--phase", "requirements")

    def test_finish_needs_an_approved_document(self):
        self.start()
        self.write_doc("Draft")
        result = self.cli("finish", "--story", "SHOP-1", "--phase", "requirements")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not Approved", result.stderr)
        self.assertFalse((self.root / REPORT).exists())

    def test_finish_writes_report_and_overview(self):
        result = self.run_phase("s1", "1.0", blocked=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split(), [REPORT, OVERVIEW])
        self.assertEqual(list((self.log.parent / "active").glob("*.json")), [])  # tagging stopped

        report = (self.root / REPORT).read_text(encoding="utf-8")
        self.assertTrue(report.startswith("---\nstory_id: SHOP-1\nphase: requirements\n"))
        self.assertIn("## Version 1.0: approved on 2026-12-09 by Vivek Sharma", report)
        self.assertIn("| Tool calls | 4 (+1 blocked) |", report)
        self.assertIn("| Questions to the user | 1 round(s), 2 question(s) |", report)
        self.assertIn("| requirements-analyst | 1 | Write 1 |", report)
        self.assertIn(f"| {DOC} | requirements-analyst Write 1 |", report)
        self.assertIn("| requirements-analyst | Bash | git commit | guard_agents:", report)
        self.assertIn("<details><summary>5 call(s)</summary>", report)

        overview = (self.root / OVERVIEW).read_text(encoding="utf-8")
        self.assertIn("| 1. requirements | 1.0 | Approved | 2026-12-09 by Vivek Sharma | 4 | 1 |", overview)
        self.assertIn("[01-requirements.md](01-requirements.md)", overview)

    def test_each_phase_gets_its_own_report(self):
        self.run_phase("s1", "1.0")
        self.start(session="s2", phase="architecture")
        self.hook("Agent", {"subagent_type": "architect"}, session="s2")
        self.hook("Write", {"file_path": str(self.root / "docs/sdlc/SHOP-1/02-architecture/architecture.md")},
                  session="s2", agent="architect")
        arch = self.root / "docs/sdlc/SHOP-1/02-architecture/architecture.md"
        arch.parent.mkdir(parents=True)
        arch.write_text('---\nstatus: Approved\nversion: "1.0"\napproved_by: Pat\napproved_on: 2026-12-10\n---\n',
                          encoding="utf-8")
        result = self.cli("finish", "--story", "SHOP-1", "--phase", "architecture")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = (self.root / "docs/sdlc/SHOP-1/reports/02-architecture.md").read_text(encoding="utf-8")
        self.assertIn("# Tool usage: SHOP-1, phase 2 (architecture)", report)
        self.assertIn("| architect | 1 | Write 1 |", report)
        self.assertNotIn("requirements-analyst", report)  # the other phase's calls stay out
        overview = (self.root / OVERVIEW).read_text(encoding="utf-8")
        self.assertIn("| 1. requirements | 1.0 |", overview)
        self.assertIn("| 2. architecture | 1.0 | Approved | 2026-12-10 by Pat | 3 | 0 | orchestrator 2, architect 1 |", overview)

    def test_new_version_goes_first_and_old_one_is_kept(self):
        self.run_phase("s1", "1.0")
        self.run_phase("s2", "1.1")
        report = (self.root / REPORT).read_text(encoding="utf-8")
        self.assertLess(report.index("## Version 1.1"), report.index("## Version 1.0"))
        # Writing a version again replaces its section instead of adding another.
        self.assertEqual(self.cli("report", "--story", "SHOP-1", "--phase", "requirements",
                                  "--version", "1.0").returncode, 0)
        report = (self.root / REPORT).read_text(encoding="utf-8")
        self.assertEqual(report.count("## Version 1.0"), 1)
        self.assertEqual(report.count("## Version 1.1"), 1)
        self.assertIn("| 1. requirements | 1.1 |", (self.root / OVERVIEW).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
