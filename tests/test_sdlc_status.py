"""Tests for scripts/sdlc_status.py and the shared pipeline helpers."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from sdlc_lib import PipelineConfigError, load_pipeline  # noqa: E402
from sdlc_status import list_stories, story_status  # noqa: E402


class StatusTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".claude" / "agents").mkdir(parents=True)
        shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", self.root / ".claude")
        (self.root / ".claude" / "agents" / "requirements-analyst.md").write_text("x")

    def tearDown(self):
        self._tmp.cleanup()

    def write_doc(self, rel, status):
        path = self.root / "docs" / "sdlc" / "SHOP-1" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\nstatus: {status}\nversion: \"1.0\"\napproved_by: Pat\n---\n", encoding="utf-8")

    def test_new_story_starts_with_requirements(self):
        result = story_status("SHOP-1", self.root)
        self.assertEqual(result["next_phase"], "requirements")
        self.assertEqual(result["branch"], "sdlc/SHOP-1")
        first, second = result["phases"][:2]
        self.assertEqual(first["status"], "not started")
        self.assertTrue(first["runnable"])
        self.assertFalse(second["runnable"])  # no architect agent in this test repo

    def test_next_phase_after_approval(self):
        self.write_doc("01-requirements/requirements.md", "Approved")
        result = story_status("SHOP-1", self.root)
        self.assertEqual(result["phases"][0]["approved_by"], "Pat")
        self.assertEqual(result["next_phase"], "architecture")
        self.assertEqual(result["phases"][0]["report"], "")
        self.write_doc("reports/01-requirements.md", "Approved")
        self.assertEqual(story_status("SHOP-1", self.root)["phases"][0]["report"],
                         "docs/sdlc/SHOP-1/reports/01-requirements.md")

    def test_draft_stays_next(self):
        self.write_doc("01-requirements/requirements.md", "Draft")
        self.assertEqual(story_status("SHOP-1", self.root)["next_phase"], "requirements")

    def test_list_stories(self):
        self.write_doc("01-requirements/requirements.md", "Draft")
        self.assertEqual(list_stories(self.root), ["SHOP-1"])

    def test_bad_config(self):
        (self.root / ".claude" / "sdlc-pipeline.json").write_text(json.dumps({"phases": [{"id": "x"}]}))
        with self.assertRaises(PipelineConfigError):
            load_pipeline(self.root)


if __name__ == "__main__":
    unittest.main()
