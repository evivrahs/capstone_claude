#!/usr/bin/env python3
"""PreToolUse hook: keep remote changes inside the SDLC pull request phase.

Blocks shell commands that change state on a remote (git push, gh pr create/merge,
gh issue/repo/release writes, gh api write calls) unless the pull request phase's
gate is met:

  * the current branch is sdlc/<STORY-ID>, and
  * every phase document in REQUIRED_APPROVED exists under docs/sdlc/<STORY-ID>/,
    is committed with no uncommitted changes, and has `status: Approved` in its
    YAML front matter.

The gate is built from committed, human-approved files, so getting past it leaves
a trace in git history.

Escape hatch for the human only: start Claude Code with SDLC_ALLOW_REMOTE=1 in its
environment. The agent cannot set it: a variable written in front of a command
(SDLC_ALLOW_REMOTE=1 git push) reaches that command, not this hook.

Exit codes follow the Claude Code hook protocol: 0 lets the command run, 2 blocks
it and the message on stderr is shown to Claude.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Phase documents the pull request phase needs approved, in pipeline order,
# relative to docs/sdlc/<STORY-ID>/.
REQUIRED_APPROVED = [
    "01-requirements/requirements.md",
    "02-design/design.md",
    "04-testing/test-report.md",
]
BRANCH_PREFIX = "sdlc/"
ALLOW_ENV = "SDLC_ALLOW_REMOTE"

_EXE = r"(?:\.exe)?[\"']?"
# One shell word, which may mix bare and quoted parts: user.name="x y"
_ARG = r"(?:[^\s\"']|\"[^\"]*\"|'[^']*')+"
# git, its global options (-C dir, -c k=v, --no-pager, --git-dir=x, ...), then push.
GIT_PUSH = re.compile(
    rf"\bgit{_EXE}(?:\s+(?:-[Cc]\s+{_ARG}|--[\w-]+(?:={_ARG})?|-\w+))*\s+push\b"
)
_GH = rf"\bgh{_EXE}(?:\s+(?:-R|--repo)\s+{_ARG})?\s+"
GH_WRITE = re.compile(
    _GH
    + r"(?:pr\s+(?:create|merge|close|reopen|edit|comment|review|ready|lock|unlock)"
    r"|issue\s+(?:create|close|reopen|edit|comment|delete|transfer|lock|unlock|pin|unpin)"
    r"|repo\s+(?:create|delete|edit|fork|rename|archive|unarchive|sync)"
    r"|release\s+(?:create|delete|edit|upload|delete-asset)"
    r"|label\s+(?:create|delete|edit|clone)"
    r"|secret\s+(?:set|delete)|variable\s+(?:set|delete)"
    r"|workflow\s+(?:run|enable|disable)|run\s+(?:rerun|cancel|delete))\b"
)
GH_API = re.compile(_GH + r"api\b(?P<rest>.*)", re.DOTALL)
GH_API_WRITE = re.compile(
    r"(?:-X|--method)[\s=]*[\"']?(?:POST|PUT|PATCH|DELETE)\b"
    r"|\s(?:-f|-F|--field|--raw-field|--input)\b",
    re.IGNORECASE,
)


def remote_action(command: str) -> str | None:
    """Return a short description of the remote-changing action, or None."""
    if GIT_PUSH.search(command):
        return "git push"
    m = GH_WRITE.search(command)
    if m:
        return " ".join(m.group(0).split()[-2:])
    for m in GH_API.finditer(command):
        if GH_API_WRITE.search(m.group("rest")):
            return "gh api (write)"
    return None


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10
    )


def front_matter(text: str) -> dict[str, str]:
    """Top-level `key: value` pairs of a document's YAML front matter."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fields
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*(?:#.*)?$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip("\"'")
    return {}  # no closing ---: not valid front matter


def gate_problems(root: Path) -> list[str]:
    """Reasons the pull request phase gate is not met (empty list: gate met)."""
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if not branch.startswith(BRANCH_PREFIX) or branch == BRANCH_PREFIX:
        return [f"current branch is '{branch or 'unknown'}', not {BRANCH_PREFIX}<STORY-ID>"]
    story = branch[len(BRANCH_PREFIX):]
    problems = []
    for name in REQUIRED_APPROVED:
        rel = f"docs/sdlc/{story}/{name}"
        path = root / rel
        if not path.is_file():
            problems.append(f"{rel} does not exist")
            continue
        if _git(root, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
            problems.append(f"{rel} is not committed")
            continue
        if _git(root, "status", "--porcelain", "--", rel).stdout.strip():
            problems.append(f"{rel} has uncommitted changes")
            continue
        status = front_matter(path.read_text(encoding="utf-8", errors="replace")).get("status", "")
        if status.lower() != "approved":
            problems.append(f"{rel} has status '{status or 'missing'}', not Approved")
    return problems


def block(message: str) -> int:
    print(message, file=sys.stderr)
    return 2


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload.get("tool_input", {}).get("command", "") or ""
    except (ValueError, AttributeError):
        return block("SDLC guardrail: could not read the hook input, so the command was blocked.")

    action = remote_action(command)
    if action is None:
        return 0
    if os.environ.get(ALLOW_ENV) == "1":
        return 0

    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
    try:
        problems = gate_problems(root)
    except (OSError, subprocess.SubprocessError) as exc:
        problems = [f"could not check the gate ({exc})"]
    if not problems:
        return 0

    reasons = "\n".join(f"  - {p}" for p in problems)
    return block(
        f"Blocked by the SDLC guardrail: '{action}' changes remote state, which only the "
        "pull request phase may do.\n"
        f"The gate is not met:\n{reasons}\n"
        "Do not try to work around this. Tell the user what you wanted to run and why; "
        f"only they can allow it, by restarting Claude Code with {ALLOW_ENV}=1."
    )


if __name__ == "__main__":
    sys.exit(main())
