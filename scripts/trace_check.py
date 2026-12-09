#!/usr/bin/env python3
"""Check traceability between a story's requirements and its architecture.

A mechanical first pass for the design review: it reads both approved documents
and reports what can be checked by IDs alone. Judging whether the design is
*good* is the reviewer's job; this only finds what is missing or dangling.

  * requirements (FR, NFR) not traced in the architecture's traceability section;
  * business rules (BR) the architecture never mentions;
  * acceptance criteria (AC) without a planned test (testing or traceability section);
  * requirement IDs the architecture cites that the requirements don't define;
  * component, interface, decision and work-item IDs (C, IF, DD, T) the architecture
    cites but never defines;
  * components and interfaces that don't appear in the traceability section.

Ranges such as "AC-1 to AC-16" count as every ID in between.

  --plan        also check the implementation plan: every component, interface and
                work item of the architecture, and every AC, appears in it; every
                design review finding other than a Note is mentioned.
  --tests DIR   also check the code's tests: every AC is named by at least one test
                file under DIR ("AC-9" in a docstring or "_ac9" in a test name).

Usage:
  python scripts/trace_check.py SHOP-142
  python scripts/trace_check.py SHOP-142 --plan
  python scripts/trace_check.py SHOP-142 --tests shop/
  python scripts/trace_check.py SHOP-142 --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sdlc_lib import REPO, PipelineConfigError, document_path, find_phase, load_pipeline  # noqa: E402

REQ_KINDS = ("FR", "NFR", "BR", "AC")
DESIGN_KINDS = ("C", "IF", "DD", "T")
KINDS = REQ_KINDS + DESIGN_KINDS
ID = re.compile(rf"\b({'|'.join(KINDS)})-(\d+)\b")
RANGE = re.compile(rf"\b({'|'.join(KINDS)})-(\d+)\s*(?:to|through|–|—|\.\.)\s*(?:\1-)?(\d+)\b")
DEFINED = re.compile(rf"^(?:\|\s*\**|#{{2,6}}\s+)({'|'.join(KINDS)})-(\d+)\b", re.MULTILINE)
SECTION = re.compile(r"^## .*$", re.MULTILINE)
FINDING = re.compile(r"^\|\s*(DR-\d+)\s*\|\s*\**\s*(Blocker|Major|Minor|Note)\b", re.MULTILINE | re.IGNORECASE)
TEST_AC = re.compile(r"(?i)(?<![a-z0-9])ac[-_]?(\d+)(?![0-9])")
TEST_FILE = re.compile(r"^(test_.*|.*_test)\.(py|js|ts|tsx|java|kt|go|rb)$")


def _key(kind: str, n: str | int) -> str:
    return f"{kind}-{int(n)}"


def referenced(text: str) -> set[str]:
    """Every ID mentioned in the text, with ranges expanded."""
    ids = {_key(k, n) for k, n in ID.findall(text)}
    for kind, lo, hi in RANGE.findall(text):
        if 0 < int(hi) - int(lo) < 100:
            ids |= {_key(kind, i) for i in range(int(lo), int(hi) + 1)}
    return ids


def defined(text: str) -> set[str]:
    """IDs that start a table row or a heading: where a document defines them."""
    return {_key(k, n) for k, n in DEFINED.findall(text)}


def section(text: str, pattern: str) -> str:
    """Body of the first `## ` section whose heading matches the pattern."""
    heads = list(SECTION.finditer(text))
    for i, h in enumerate(heads):
        if re.search(pattern, h.group(0), re.IGNORECASE):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            return text[h.end():end]
    return ""


def _sorted(ids: set[str]) -> list[str]:
    return sorted(ids, key=lambda s: (KINDS.index(s.split("-")[0]), int(s.split("-")[1])))


def _of(ids: set[str], *kinds: str) -> set[str]:
    return {i for i in ids if i.split("-")[0] in kinds}


def check(requirements: str, architecture: str) -> dict:
    req_defined = _of(defined(requirements), *REQ_KINDS)
    arch_defined = _of(defined(architecture), *DESIGN_KINDS)
    arch_refs = referenced(architecture)
    trace = section(architecture, r"traceab")
    trace_refs = referenced(trace) if trace else arch_refs
    test_refs = referenced(section(architecture, r"test")) | referenced(trace)
    return {
        "counts": {k: len(_of(req_defined | arch_defined, k)) for k in KINDS},
        "traceability_section_found": bool(trace),
        "not_traced": _sorted(_of(req_defined, "FR", "NFR") - trace_refs),
        "business_rules_not_mentioned": _sorted(_of(req_defined, "BR") - arch_refs),
        "acceptance_criteria_without_test": _sorted(_of(req_defined, "AC") - test_refs),
        "unknown_requirement_ids": _sorted(_of(arch_refs, *REQ_KINDS) - req_defined),
        "undefined_design_ids": _sorted(_of(arch_refs, *DESIGN_KINDS) - arch_defined),
        "design_elements_not_traced": _sorted(_of(arch_defined, "C", "IF") - trace_refs),
    }


def check_plan(requirements: str, architecture: str, review: str, plan: str) -> dict:
    plan_refs = referenced(plan)
    open_findings = {f"DR-{int(n.split('-')[1])}" for n, sev in FINDING.findall(review) if sev.lower() != "note"}
    mentioned = {f"DR-{int(n)}" for n in re.findall(r"\bDR-(\d+)\b", plan)}
    return {
        "design_not_in_plan": _sorted(_of(defined(architecture), "C", "IF", "T") - plan_refs),
        "acceptance_criteria_not_in_plan": _sorted(_of(defined(requirements), "AC") - plan_refs),
        "review_findings_not_in_plan": sorted(open_findings - mentioned, key=lambda s: int(s[3:])),
    }


def test_files(directory: Path) -> list[Path]:
    skip = {".venv", "venv", "node_modules", ".git", "__pycache__"}
    return sorted(f for f in directory.rglob("*")
                  if f.is_file() and TEST_FILE.match(f.name) and not skip & set(f.parts))


def check_tests(requirements: str, directory: Path) -> dict:
    files = test_files(directory)
    named = set()
    for f in files:
        named |= {f"AC-{int(n)}" for n in TEST_AC.findall(f.read_text(encoding="utf-8", errors="replace"))}
    acs = _of(defined(requirements), "AC")
    return {"test_files": len(files), "acceptance_criteria_without_a_test": _sorted(acs - named)}


PROBLEMS = {
    "not_traced": "FRs/NFRs not in the traceability section",
    "business_rules_not_mentioned": "business rules the architecture never mentions",
    "acceptance_criteria_without_test": "ACs without a planned test",
    "unknown_requirement_ids": "requirement IDs cited but not defined in the requirements",
    "undefined_design_ids": "C/IF/DD/T IDs cited but not defined in the architecture",
    "design_elements_not_traced": "components/interfaces not in the traceability section",
    "design_not_in_plan": "C/IF/T IDs of the architecture not in the plan",
    "acceptance_criteria_not_in_plan": "ACs not in the plan",
    "review_findings_not_in_plan": "design review findings (not Notes) the plan doesn't mention",
    "acceptance_criteria_without_a_test": "ACs no test file names",
}


def to_text(story: str, result: dict) -> str:
    counts = ", ".join(f"{k} {n}" for k, n in result["counts"].items() if n)
    lines = [f"Traceability check for {story}: {counts}"]
    if not result["traceability_section_found"]:
        lines.append("  ! no traceability section found; checked the whole architecture instead")
    if "test_files" in result:
        lines.append(f"  test files found: {result['test_files']}")
    for key, label in PROBLEMS.items():
        if key not in result:
            continue
        ids = result[key]
        lines.append(f"  {'OK ' if not ids else 'GAP'} {label}: {', '.join(ids) if ids else 'none'}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("story")
    parser.add_argument("--plan", action="store_true", help="also check the implementation plan")
    parser.add_argument("--tests", type=Path, metavar="DIR", help="also check that each AC has a test under DIR")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--root", type=Path, default=REPO, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        config = load_pipeline(args.root)
        def read(phase_id: str) -> str:
            path = args.root / document_path(config, args.story, find_phase(config, phase_id))
            return path.read_text(encoding="utf-8")

        requirements, architecture = read("requirements"), read("architecture")
        result = check(requirements, architecture)
        if args.plan:
            result.update(check_plan(requirements, architecture, read("design-review"), read("implementation-plan")))
        if args.tests:
            directory = args.tests if args.tests.is_absolute() else args.root / args.tests
            if not directory.is_dir():
                raise OSError(f"no such directory: {args.tests}")
            result.update(check_tests(requirements, directory))
    except (PipelineConfigError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(json.dumps(result, indent=2) + "\n" if args.json else to_text(args.story, result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
