#!/usr/bin/env python3
"""PreToolUse hook: keep remote changes inside the SDLC pull request phase.

Blocks shell commands that change state on a remote (git push, gh pr create/merge,
gh issue/repo/release writes, gh api write calls) unless the pull request phase's
gate is met:

  * the current branch is sdlc/<STORY-ID>, and
  * every phase marked "required_before_remote" in .claude/sdlc-pipeline.json has
    its document under docs/sdlc/<STORY-ID>/ committed, unchanged, and with
    `status: Approved` in its YAML front matter, and
  * the pipeline config itself is committed and unchanged.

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

# Shared pipeline helpers live in scripts/sdlc_lib.py (config + front matter parser).
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
try:
    from sdlc_lib import CONFIG_REL, PipelineConfigError, document_path, front_matter, load_pipeline
except ImportError:  # handled in gate_problems: no helpers means the gate can't be met
    load_pipeline = None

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


def _clean_and_committed(root: Path, rel: str) -> str | None:
    """Problem with a file that must be committed and unchanged, or None."""
    if not (root / rel).is_file():
        return f"{rel} does not exist"
    if _git(root, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        return f"{rel} is not committed"
    if _git(root, "status", "--porcelain", "--", rel).stdout.strip():
        return f"{rel} has uncommitted changes"
    return None


def gate_problems(root: Path) -> list[str]:
    """Reasons the pull request phase gate is not met (empty list: gate met)."""
    if load_pipeline is None:
        return ["scripts/sdlc_lib.py could not be imported"]
    try:
        config = load_pipeline(root)
    except PipelineConfigError as exc:
        return [str(exc)]
    # The config decides which phases are required, so it must not be edited locally.
    problem = _clean_and_committed(root, CONFIG_REL.as_posix())
    if problem:
        return [problem]
    required = [p for p in config["phases"] if p.get("required_before_remote")]
    if not required:
        return [f"{CONFIG_REL.as_posix()} marks no phase as required_before_remote"]

    prefix = config["branch_prefix"]
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if not branch.startswith(prefix) or branch == prefix:
        return [f"current branch is '{branch or 'unknown'}', not {prefix}<STORY-ID>"]
    story = branch[len(prefix):]
    problems = []
    for phase in required:
        rel = document_path(config, story, phase)
        problem = _clean_and_committed(root, rel)
        if problem:
            problems.append(problem)
            continue
        text = (root / rel).read_text(encoding="utf-8", errors="replace")
        status = front_matter(text).get("status", "")
        if status.lower() != "approved":
            problems.append(f"{rel} has status '{status or 'missing'}', not Approved")
    return problems


def log_blocked(payload: dict, root: Path, reason: str) -> None:
    """Record the blocked call in the tool-usage log; a blocked call is never logged otherwise."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from log_tool_use import record

        record(payload, root, {"blocked": reason})
    except Exception:  # logging must never change the guard's decision
        pass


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

    log_blocked(payload, root, f"guard_remote: {action}; " + "; ".join(problems))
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
