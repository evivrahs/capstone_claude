#!/usr/bin/env python3
"""Show where a story is in the SDLC pipeline.

For each phase in .claude/sdlc-pipeline.json it reports whether the phase can run
(its agent exists in .claude/agents/), and the status and version of its document
from the front matter, and its tool-usage report if there is one. It also names
the next phase to run.

Usage:
  python scripts/sdlc_status.py SHOP-142          # table for people
  python scripts/sdlc_status.py SHOP-142 --json   # for the /sdlc orchestrator
  python scripts/sdlc_status.py --list            # stories that have a folder
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sdlc_lib import REPO, PipelineConfigError, document_path, front_matter, load_pipeline, report_path  # noqa: E402

STORY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def story_status(story: str, root: Path = REPO) -> dict:
    config = load_pipeline(root)
    phases = []
    next_phase = None
    for p in config["phases"]:
        rel = document_path(config, story, p)
        path = root / rel
        fm = front_matter(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else {}
        status = fm.get("status") or ("missing front matter" if path.is_file() else "not started")
        entry = {
            "id": p["id"],
            "number": p["number"],
            "document": rel,
            "agent": p["agent"],
            "runnable": (root / ".claude" / "agents" / f"{p['agent']}.md").is_file(),
            "status": status,
            "version": fm.get("version", ""),
            "approved_by": fm.get("approved_by", ""),
            "approved_on": fm.get("approved_on", ""),
            "report": report_path(config, story, p) if (root / report_path(config, story, p)).is_file() else "",
        }
        phases.append(entry)
        if next_phase is None and status.lower() != "approved":
            next_phase = entry["id"]
    return {
        "story": story,
        "branch": f"{config['branch_prefix']}{story}",
        "phases": phases,
        "next_phase": next_phase,  # None when every phase is approved
    }


def list_stories(root: Path = REPO) -> list[str]:
    docs = root / load_pipeline(root)["docs_root"]
    return sorted(d.name for d in docs.iterdir() if d.is_dir()) if docs.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("story", nargs="?", help="story ID, e.g. SHOP-142")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--list", action="store_true", help="list stories")
    args = parser.parse_args(argv)
    try:
        if args.list:
            stories = list_stories()
            print(json.dumps(stories) if args.json else "\n".join(stories) or "(no stories yet)")
            return 0
        if not args.story or not STORY_ID.match(args.story):
            parser.error("give a story ID such as SHOP-142 (letters, digits, . _ -)")
        result = story_status(args.story)
    except PipelineConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"Story {result['story']}  (branch {result['branch']})")
    for p in result["phases"]:
        runnable = "" if p["runnable"] else "  [agent not built yet]"
        version = f" v{p['version']}" if p["version"] else ""
        approved = f" by {p['approved_by']} on {p['approved_on']}" if p["status"].lower() == "approved" else ""
        report = f"  (tool usage: {p['report']})" if p["report"] else ""
        print(f"  {p['number']}. {p['id']:<15} {p['status']}{version}{approved}{runnable}{report}")
    print(f"Next phase: {result['next_phase'] or 'none, all phases approved'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
