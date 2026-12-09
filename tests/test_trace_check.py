"""Tests for scripts/trace_check.py."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from trace_check import check, defined, referenced  # noqa: E402

REQUIREMENTS = """---
status: Approved
---
## 5. Functional requirements
| ID | Requirement |
| --- | --- |
| FR-1 | Save a card |
| FR-2 | List cards |
| FR-3 | Delete a card |
## 6. Business rules
| BR-1 | At most 5 cards |
| BR-2 | One default |
## 9. Non-functional requirements
| NFR-1 | Security | p95 under 500 ms |
## 11. Acceptance criteria
### AC-1: Save (verifies FR-1)
### AC-2: List (verifies FR-2)
### AC-3: Delete (verifies FR-3)
"""

ARCHITECTURE = """---
status: Approved
---
## 4. Components
| ID | Component |
| --- | --- |
| C-1 | Card service, enforces BR-1 |
| C-2 | Settings |
## 6. Interfaces
### IF-1: POST /cards (FR-1)
## 13. Design decisions
| DD-1 | Use Stripe | see C-3 and FR-9 |
## 14. Testing approach
| AC-1 to AC-2 | Integration | ... |
## 22. Traceability
| Requirement | Components | Interfaces |
| --- | --- | --- |
| FR-1 | C-1 | IF-1 |
| FR-2 | C-1 | — |
| NFR-1 | C-1 | — |
"""


class UnitTests(unittest.TestCase):
    def test_references_expand_ranges_and_match_whole_ids(self):
        self.assertEqual(referenced("AC-1 to AC-3, FR-2"), {"AC-1", "AC-2", "AC-3", "FR-2"})
        self.assertEqual(referenced("AC-8 and SHOP-142"), {"AC-8"})  # no C-8, no stray IDs
        self.assertEqual(referenced("C-1–3"), {"C-1", "C-2", "C-3"})

    def test_definitions_are_table_rows_and_headings(self):
        self.assertEqual(defined("| FR-1 | x |\n### AC-2: y\nsee FR-3\n"), {"FR-1", "AC-2"})

    def test_finds_each_kind_of_gap(self):
        result = check(REQUIREMENTS, ARCHITECTURE)
        self.assertTrue(result["traceability_section_found"])
        self.assertEqual(result["not_traced"], ["FR-3"])
        self.assertEqual(result["business_rules_not_mentioned"], ["BR-2"])
        self.assertEqual(result["acceptance_criteria_without_test"], ["AC-3"])
        self.assertEqual(result["unknown_requirement_ids"], ["FR-9"])
        self.assertEqual(result["undefined_design_ids"], ["C-3"])
        self.assertEqual(result["design_elements_not_traced"], ["C-2"])
        self.assertEqual(result["counts"]["FR"], 3)


class CliTests(unittest.TestCase):
    def test_reads_the_story_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude").mkdir()
            shutil.copy(REPO / ".claude" / "sdlc-pipeline.json", root / ".claude")
            story = root / "docs" / "sdlc" / "SHOP-1"
            (story / "01-requirements").mkdir(parents=True)
            (story / "02-architecture").mkdir()
            (story / "01-requirements" / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
            (story / "02-architecture" / "architecture.md").write_text(ARCHITECTURE, encoding="utf-8")
            script = [sys.executable, str(REPO / "scripts" / "trace_check.py"), "SHOP-1", "--root", str(root)]
            text = subprocess.run(script, capture_output=True, text=True)
            self.assertEqual(text.returncode, 0, text.stderr)
            self.assertIn("GAP FRs/NFRs not in the traceability section: FR-3", text.stdout)
            data = json.loads(subprocess.run(script + ["--json"], capture_output=True, text=True).stdout)
            self.assertEqual(data["not_traced"], ["FR-3"])
            missing = subprocess.run(script[:2] + ["SHOP-2", "--root", str(root)], capture_output=True, text=True)
            self.assertEqual(missing.returncode, 1)


if __name__ == "__main__":
    unittest.main()
