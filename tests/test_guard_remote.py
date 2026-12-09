"""Tests for the SDLC remote guardrail hook (.claude/hooks/guard_remote.py)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "guard_remote.py"
CONFIG = REPO / ".claude" / "sdlc-pipeline.json"
sys.path.insert(0, str(HOOK.parent))

from guard_remote import front_matter, gate_problems, remote_action  # noqa: E402

REQUIRED_APPROVED = [
    f"{p['folder']}/{p['document']}"
    for p in json.loads(CONFIG.read_text(encoding="utf-8"))["phases"]
    if p.get("required_before_remote")
]

BLOCKED = [
    "git push",
    "git push origin sdlc/SHOP-142",
    "git -C some/dir push --force",
    'git -c user.name="x y" --no-pager push',
    "cd repo && git push -u origin HEAD",
    "git.exe push",
    'bash -c "git push"',
    "& git push origin main",
    "gh pr create --draft --title x",
    "gh -R owner/repo pr merge 3",
    "gh issue comment 5 --body hi",
    "gh release create v1",
    "gh api repos/o/r/pulls -X POST",
    "gh api --method=delete repos/o/r",
    "gh api repos/o/r/issues -f title=x",
]
ALLOWED = [
    "git status",
    "git commit -m 'push the button'",
    "git log --grep push",
    "git fetch origin",
    "git pull",
    "git stash push -m wip",  # local, despite the word "push"
    "echo done; git log",
    "gh pr view 3",
    "gh pr list",
    "gh api repos/o/r/pulls",
    "python scripts/read_story.py samples/x.docx",
]


class RemoteActionTests(unittest.TestCase):
    def test_blocked(self):
        for cmd in BLOCKED:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(remote_action(cmd))

    def test_allowed(self):
        for cmd in ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertIsNone(remote_action(cmd))


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


class GateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "test@example.com")
        git(self.root, "config", "user.name", "Test")
        git(self.root, "config", "core.autocrlf", "false")
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "sdlc-pipeline.json").write_text(
            CONFIG.read_text(encoding="utf-8"), encoding="utf-8"
        )
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "init")

    def tearDown(self):
        self._tmp.cleanup()

    def write_artifacts(self, story, status="Approved", names=REQUIRED_APPROVED):
        folder = self.root / "docs" / "sdlc" / story
        for name in names:
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"---\nstatus: {status}\n---\n# {name}\n", encoding="utf-8")

    def run_hook(self, command, env_extra=None):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        env.pop("SDLC_ALLOW_REMOTE", None)
        env.update(env_extra or {})
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        return subprocess.run(
            [sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, env=env
        )

    def test_wrong_branch(self):
        self.assertIn("not sdlc/", gate_problems(self.root)[0])

    def test_missing_and_unapproved_artifacts(self):
        git(self.root, "switch", "-q", "-c", "sdlc/SHOP-142")
        self.write_artifacts("SHOP-142", status="Draft", names=[REQUIRED_APPROVED[0]])
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "req")
        problems = "\n".join(gate_problems(self.root))
        self.assertIn("01-requirements/requirements.md has status 'Draft', not Approved", problems)
        self.assertIn("02-architecture/architecture.md does not exist", problems)
        self.assertIn("06-review/code-review.md does not exist", problems)
        self.assertIn("07-verify/verification-report.md does not exist", problems)
        self.assertNotIn("05-implementation", problems)  # not required before a push

    def test_uncommitted_artifacts_fail(self):
        git(self.root, "switch", "-q", "-c", "sdlc/SHOP-142")
        self.write_artifacts("SHOP-142")
        self.assertTrue(all("not committed" in p for p in gate_problems(self.root)))

    def test_gate_met(self):
        git(self.root, "switch", "-q", "-c", "sdlc/SHOP-142")
        self.write_artifacts("SHOP-142")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "artifacts")
        self.assertEqual(gate_problems(self.root), [])
        self.assertEqual(self.run_hook("git push -u origin HEAD").returncode, 0)

    def test_hook_blocks_and_explains(self):
        result = self.run_hook("git push origin main")
        self.assertEqual(result.returncode, 2)
        self.assertIn("SDLC guardrail", result.stderr)
        self.assertIn("not sdlc/", result.stderr)
        # A blocked call never reaches the logging hook, so the guard logs it itself.
        log = self.root / ".claude" / "logs" / "tool-usage.jsonl"
        entry = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertTrue(entry["blocked"].startswith("guard_remote: git push"))

    def test_hook_allows_local_commands(self):
        self.assertEqual(self.run_hook("git status").returncode, 0)

    def test_human_escape_hatch(self):
        self.assertEqual(self.run_hook("git push", {"SDLC_ALLOW_REMOTE": "1"}).returncode, 0)

    def test_config_must_be_committed_and_unchanged(self):
        git(self.root, "switch", "-q", "-c", "sdlc/SHOP-142")
        self.write_artifacts("SHOP-142")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "artifacts")
        config = self.root / ".claude" / "sdlc-pipeline.json"
        data = json.loads(config.read_text(encoding="utf-8"))
        for phase in data["phases"]:
            phase["required_before_remote"] = False
        config.write_text(json.dumps(data), encoding="utf-8")
        self.assertIn("uncommitted changes", gate_problems(self.root)[0])
        git(self.root, "commit", "-q", "-am", "loosen gate")
        self.assertIn("marks no phase", gate_problems(self.root)[0])

    def test_missing_config_blocks(self):
        (self.root / ".claude" / "sdlc-pipeline.json").unlink()
        self.assertIn("cannot read", gate_problems(self.root)[0])

    def test_bad_input_is_blocked(self):
        result = subprocess.run(
            [sys.executable, str(HOOK)], input="not json", capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 2)


class FrontMatterTests(unittest.TestCase):
    def test_reads_top_level_fields(self):
        text = (
            '---\nstatus: "Approved"  # Draft | Approved\nversion: 1.1\n'
            "tools_used:\n  - tool: Bash\n---\n# Doc\n"
        )
        fm = front_matter(text)
        self.assertEqual(fm["status"], "Approved")
        self.assertEqual(fm["version"], "1.1")
        self.assertNotIn("tool", fm)

    def test_status_outside_front_matter_does_not_count(self):
        self.assertEqual(front_matter("# Doc\n\nstatus: Approved\n"), {})
        self.assertEqual(front_matter("---\nstatus: Approved\n# never closed\n"), {})


if __name__ == "__main__":
    unittest.main()
