"""Tests that all eight phases are built consistently, and for the phase 4-8 helpers.

Checks every phase in .claude/sdlc-pipeline.json against its agent, skill and
template; that the agent guard keeps each agent in its own folder; and the
plan/test checks of scripts/trace_check.py and scripts/pr_body.py.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from pr_body import PullRequestDocError, pull_request  # noqa: E402
from sdlc_lib import front_matter, front_matter_list, load_pipeline  # noqa: E402
from trace_check import check_plan, check_tests  # noqa: E402

CONFIG = load_pipeline(REPO)
GUARD = REPO / ".claude" / "hooks" / "guard_agents.py"


def frontmatter_names(text):
    """`name:` and the `skills:` list of an agent or skill file."""
    return front_matter(text).get("name", ""), front_matter_list(text, "skills")


class PipelineCompleteTests(unittest.TestCase):
    def test_every_phase_has_its_agent_skill_and_template(self):
        self.assertEqual([p["number"] for p in CONFIG["phases"]], list(range(1, 9)))
        for phase in CONFIG["phases"]:
            with self.subTest(phase=phase["id"]):
                agent = (REPO / ".claude" / "agents" / f"{phase['agent']}.md").read_text(encoding="utf-8")
                name, skills = frontmatter_names(agent)
                self.assertEqual(name, phase["agent"])
                self.assertEqual(skills, [phase["skill"]], "the agent must preload its phase's skill")
                self.assertIn("STATUS: DRAFT_READY", agent)
                self.assertIn(f"{phase['folder']}/", agent + phase["document"])

                skill_dir = REPO / ".claude" / "skills" / phase["skill"]
                skill = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
                self.assertEqual(frontmatter_names(skill)[0], phase["skill"])
                self.assertIn(f"--phase {phase['id']}", skill, "standalone mode must tag the phase's tool calls")
                self.assertIn(phase["document"], skill)

                template = front_matter((skill_dir / "template.md").read_text(encoding="utf-8"))
                self.assertEqual(template["phase"], phase["id"])
                self.assertEqual(template["status"], "Draft")
                self.assertEqual(template["approved_by"], "null")

    def test_review_phases_name_a_real_earlier_phase(self):
        ids = [p["id"] for p in CONFIG["phases"]]
        for phase in CONFIG["phases"]:
            if "reviews" in phase:
                self.assertLess(ids.index(phase["reviews"]), ids.index(phase["id"]))
        self.assertEqual([p["id"] for p in CONFIG["phases"] if p.get("opens_pull_request")], ["pull-request"])

    def test_later_templates_list_every_earlier_phase_as_input(self):
        phases = CONFIG["phases"]
        for i, phase in enumerate(phases[2:], start=2):
            text = (REPO / ".claude" / "skills" / phase["skill"] / "template.md").read_text(encoding="utf-8")
            inputs = [item.split(" v")[0] for item in front_matter_list(text, "inputs")]
            expected = [f"{p['folder']}/{p['document']}" for p in phases[:i]]
            self.assertEqual(inputs, expected, phase["id"])


class AgentGuardTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".claude").mkdir()
        shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", self.root / ".claude")

    def tearDown(self):
        self._tmp.cleanup()

    def run_hook(self, agent, tool, tool_input):
        payload = {"tool_name": tool, "tool_input": tool_input, "agent_type": agent}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload), text=True,
                              capture_output=True, env=env)

    def test_each_agent_writes_its_template_only_in_its_own_folder(self):
        phases = CONFIG["phases"]
        for i, phase in enumerate(phases):
            with self.subTest(agent=phase["agent"]):
                template = (REPO / ".claude" / "skills" / phase["skill"] / "template.md").read_text(encoding="utf-8")
                own = self.root / "docs/sdlc/SHOP-1" / phase["folder"] / phase["document"]
                ok = self.run_hook(phase["agent"], "Write", {"file_path": str(own), "content": template})
                self.assertEqual(ok.returncode, 0, ok.stderr)
                other = phases[(i + 1) % len(phases)]
                elsewhere = self.root / "docs/sdlc/SHOP-1" / other["folder"] / other["document"]
                blocked = self.run_hook(phase["agent"], "Write", {"file_path": str(elsewhere), "content": "x"})
                self.assertEqual(blocked.returncode, 2)

    def test_only_the_implementer_writes_code(self):
        code = str(self.root / "shop" / "app.py")
        self.assertEqual(self.run_hook("implementer", "Write", {"file_path": code, "content": "x"}).returncode, 0)
        for agent in ("planner", "code-reviewer", "verifier", "pr-author"):
            with self.subTest(agent=agent):
                result = self.run_hook(agent, "Edit", {"file_path": code, "new_string": "x"})
                self.assertEqual(result.returncode, 2)

    def test_no_agent_commits_or_pushes(self):
        for agent in ("implementer", "pr-author"):
            for command in ("git commit -am wip", "git push -u origin sdlc/SHOP-1", "git switch main"):
                with self.subTest(agent=agent, command=command):
                    self.assertEqual(self.run_hook(agent, "Bash", {"command": command}).returncode, 2)
        self.assertEqual(self.run_hook("code-reviewer", "Bash", {"command": "git diff main...HEAD -- shop/"}).returncode, 0)


REQUIREMENTS = "| AC-1 | a |\n| AC-2 | b |\n| AC-3 | c |\n"
ARCHITECTURE = "| C-1 | x |\n| C-2 | y |\n### IF-1: z\n| T-1 | w |\n| T-2 | v |\n"
REVIEW = "| ID | Severity |\n| DR-1 | Major | x |\n| DR-2 | Note | y |\n| DR-3 | Minor | z |\n"
PLAN = "| IT-1 | build | T-1, C-1, IF-1 | AC-1, AC-2 |\n| DR-1 | Major | IT-1 |\n"


class PlanAndTestCheckTests(unittest.TestCase):
    def test_plan_check(self):
        result = check_plan(REQUIREMENTS, ARCHITECTURE, REVIEW, PLAN)
        self.assertEqual(result["design_not_in_plan"], ["C-2", "T-2"])
        self.assertEqual(result["acceptance_criteria_not_in_plan"], ["AC-3"])
        self.assertEqual(result["review_findings_not_in_plan"], ["DR-3"])  # DR-2 is a Note

    def test_test_check_finds_ac_ids_in_test_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            shop = Path(tmp)
            (shop / "tests").mkdir()
            (shop / "tests" / "test_cards.py").write_text(
                'def test_save_card_ac1():\n    """AC-2: list"""\n', encoding="utf-8")
            (shop / "app.py").write_text("# AC-3 is handled here, but this isn't a test\n", encoding="utf-8")
            (shop / ".venv").mkdir()
            (shop / ".venv" / "test_vendor.py").write_text("# AC-3\n", encoding="utf-8")
            result = check_tests(REQUIREMENTS, shop)
        self.assertEqual(result["test_files"], 1)
        self.assertEqual(result["acceptance_criteria_without_a_test"], ["AC-3"])


PR_DOC = """---
story_id: SHOP-1
phase: pull-request
status: {status}
version: "1.0"
pr_title: "SHOP-1: Save cards"
head: "sdlc/SHOP-1"
base: "main"
---

# Pull request

<!-- pr-body -->
## Summary

- Customers can save a card.
<!-- /pr-body -->

## Change history
"""


class PrBodyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".claude").mkdir()
        shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", self.root / ".claude")
        self.doc = self.root / "docs/sdlc/SHOP-1/08-pull-request/pull-request.md"
        self.doc.parent.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_extracts_the_approved_title_and_body(self):
        self.doc.write_text(PR_DOC.format(status="Approved"), encoding="utf-8")
        pr = pull_request("SHOP-1", self.root)
        self.assertEqual((pr["title"], pr["head"], pr["base"]), ("SHOP-1: Save cards", "sdlc/SHOP-1", "main"))
        self.assertEqual(pr["body"], "## Summary\n\n- Customers can save a card.\n")
        out = self.root / "body.md"
        cli = subprocess.run([sys.executable, str(REPO / "scripts" / "pr_body.py"), "SHOP-1",
                              "--out", str(out), "--root", str(self.root)], capture_output=True, text=True)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertEqual(cli.stdout.strip(), "SHOP-1: Save cards")
        self.assertNotIn("Change history", out.read_text(encoding="utf-8"))

    def test_refuses_a_draft_or_a_missing_body(self):
        self.doc.write_text(PR_DOC.format(status="Draft"), encoding="utf-8")
        with self.assertRaisesRegex(PullRequestDocError, "not Approved"):
            pull_request("SHOP-1", self.root)
        self.doc.write_text(re.sub(r"<!-- /?pr-body -->", "", PR_DOC.format(status="Approved")), encoding="utf-8")
        with self.assertRaisesRegex(PullRequestDocError, "pr-body markers"):
            pull_request("SHOP-1", self.root)
        with self.assertRaisesRegex(PullRequestDocError, "doesn't exist"):
            pull_request("SHOP-2", self.root)


if __name__ == "__main__":
    unittest.main()
