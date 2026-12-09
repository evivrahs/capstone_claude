#!/usr/bin/env python3
"""Extract a story's pull request title and description from its phase 8 document.

The pull request phase writes docs/sdlc/<STORY-ID>/08-pull-request/pull-request.md
with the title in the front matter (`pr_title`) and the description between
`<!-- pr-body -->` and `<!-- /pr-body -->`. The approval gate uses this script to
open the pull request with exactly that approved text.

It refuses a document that isn't Approved, so a draft can never become a pull
request.

Usage:
  python scripts/pr_body.py SHOP-142 --out <file>   # writes the body, prints the title
  python scripts/pr_body.py SHOP-142 --json         # {"title", "head", "base", "body"}
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sdlc_lib import REPO, PipelineConfigError, document_path, front_matter, load_pipeline  # noqa: E402

BODY = re.compile(r"<!--\s*pr-body\s*-->\s*\n(.*?)\n\s*<!--\s*/pr-body\s*-->", re.DOTALL)


class PullRequestDocError(Exception):
    pass


def pull_request(story: str, root: Path = REPO) -> dict:
    config = load_pipeline(root)
    phase = next((p for p in config["phases"] if p.get("opens_pull_request")), None)
    if phase is None:
        raise PullRequestDocError("no phase has opens_pull_request in the pipeline config")
    path = root / document_path(config, story, phase)
    if not path.is_file():
        raise PullRequestDocError(f"{path.relative_to(root).as_posix()} doesn't exist")
    text = path.read_text(encoding="utf-8")
    fm = front_matter(text)
    if fm.get("status", "").lower() != "approved":
        raise PullRequestDocError(f"{path.name} is {fm.get('status') or 'missing its status'}, not Approved")
    match = BODY.search(text)
    if not fm.get("pr_title") or not match or not match.group(1).strip():
        raise PullRequestDocError(f"{path.name} needs pr_title and a body between the pr-body markers")
    return {
        "title": fm["pr_title"],
        "head": fm.get("head") or f"{config['branch_prefix']}{story}",
        "base": fm.get("base") or "main",
        "body": match.group(1).strip() + "\n",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("story")
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument("--out", type=Path, help="write the body to this file and print the title")
    out.add_argument("--json", action="store_true")
    parser.add_argument("--root", type=Path, default=REPO, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        pr = pull_request(args.story, args.root)
    except (PipelineConfigError, PullRequestDocError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(pr, indent=2))
    else:
        args.out.write_text(pr["body"], encoding="utf-8")
        print(pr["title"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
