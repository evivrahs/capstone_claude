#!/usr/bin/env python3
"""PreToolUse hook: keep each phase agent inside its role.

Applies only to tool calls made by a phase agent: a subagent whose type matches
an "agent" in .claude/sdlc-pipeline.json. Calls from the main conversation (the
/sdlc orchestrator) and from other subagents are left alone.

A phase agent:
  * may write files only inside its own phase folder,
    docs/sdlc/<STORY-ID>/<phase folder>/ (plus any "extra_writable" path prefixes
    its phase lists in the config, e.g. source code for implementation);
  * may not record an approval: writing `status: Approved`, a non-null
    `approved_by`/`approved_on`, or a filled-in `tools_used` list is blocked;
  * may run only read-only git commands (status, log, diff, show, ...).

Limitations: shell commands other than git (e.g. `cp`, output redirection) are not
inspected, so this is a guardrail for an agent following its instructions, not a
sandbox. Exit 2 blocks the call; the message on stderr goes back to the agent.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
try:
    from sdlc_lib import PipelineConfigError, load_pipeline
except ImportError:
    load_pipeline = None


def log_blocked(payload: dict, root: Path, reason: str) -> None:
    """Record the blocked call in the tool-usage log; a blocked call is never logged otherwise."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from log_tool_use import record

        record(payload, root, {"blocked": reason})
    except Exception:  # logging must never change the guard's decision
        pass

READ_ONLY_GIT = {
    "status", "log", "diff", "show", "ls-files", "rev-parse", "blame", "grep",
    "cat-file", "describe", "shortlog", "ls-tree", "merge-base", "name-rev",
}
GIT_CALL = re.compile(r"(?:^|[\s;&|(\"'`])git(?:\.exe)?[\"']?\s+(?P<rest>[^;&|\n]*)")
FILE_TOOLS = {"Write": "content", "Edit": "new_string", "NotebookEdit": "new_source"}
APPROVAL = re.compile(
    r"^\s*status:\s*[\"']?approved\b"
    r"|^\s*approved_(?:by|on):\s*(?!null\b|~|$)\S"
    r"|^\s*tools_used:\s*(?:#.*)?$",  # a list form means someone filled it in
    re.IGNORECASE | re.MULTILINE,
)


# `git branch` only reads when it is given nothing but these flags; a name creates,
# and -d/-D/-m delete or rename.
READ_ONLY_BRANCH_FLAGS = {"--show-current", "--list", "-l", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose"}


def git_calls(command: str) -> list[tuple[str, list[str]]]:
    """(subcommand, its arguments) for each git call in a shell command."""
    calls = []
    for m in GIT_CALL.finditer(command):
        try:
            words = shlex.split(m.group("rest"), posix=True)
        except ValueError:
            words = m.group("rest").split()
        i = 0
        while i < len(words) and words[i].startswith("-"):
            i += 2 if words[i] in ("-C", "-c") else 1
        calls.append((words[i], words[i + 1:]) if i < len(words) else ("", []))
    return calls


def git_subcommands(command: str) -> list[str]:
    return [sub for sub, _ in git_calls(command)]


def is_read_only(sub: str, args: list[str]) -> bool:
    if sub == "branch":
        return all(a in READ_ONLY_BRANCH_FLAGS for a in args)
    return sub in READ_ONLY_GIT


def _relative(path: str, root: Path) -> str | None:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return None


def problems_for(tool: str, tool_input: dict, phase: dict, config: dict, root: Path) -> list[str]:
    who = phase["agent"]
    if tool in ("Bash", "PowerShell"):
        bad = [s or "(none)" for s, args in git_calls(tool_input.get("command", "")) if not is_read_only(s, args)]
        if bad:
            return [f"{who} may run only read-only git commands; blocked: git {', git '.join(bad)}"]
        return []
    if tool in FILE_TOOLS:
        raw = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        rel = _relative(raw, root)
        allowed = re.compile(
            rf"^{re.escape(config['docs_root'])}/[^/]+/{re.escape(phase['folder'])}/"
        )
        extra = phase.get("extra_writable", [])
        if rel is None or not (allowed.match(rel) or any(rel.startswith(p) for p in extra)):
            where = f"{config['docs_root']}/<STORY-ID>/{phase['folder']}/"
            return [f"{who} may write only inside {where}; blocked: {rel or raw}"]
        if APPROVAL.search(tool_input.get(FILE_TOOLS[tool]) or ""):
            return [
                f"{who} may not record an approval (status: Approved, approved_by, "
                "approved_on) or fill in tools_used; the orchestrator does that after "
                "the user approves"
            ]
    return []


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0  # nothing to judge; the remote guard handles unreadable input
    agent = payload.get("agent_type")
    if not agent or load_pipeline is None:
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
    try:
        config = load_pipeline(root)
    except PipelineConfigError:
        return 0
    phase = next((p for p in config["phases"] if p["agent"] == agent), None)
    if phase is None:
        return 0
    problems = problems_for(payload.get("tool_name", ""), payload.get("tool_input") or {}, phase, config, root)
    if not problems:
        return 0
    log_blocked(payload, root, "guard_agents: " + "; ".join(problems))
    print(
        "Blocked by the SDLC agent guardrail: " + "; ".join(problems) + ".\n"
        "Do not try another way. Finish with what you may do, and mention the blocked "
        "step in your reply to the orchestrator.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
