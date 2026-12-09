#!/usr/bin/env python3
"""PostToolUse hook: record every tool call in .claude/logs/tool-usage.jsonl.

Each phase of the SDLC pipeline lists the tools it used in its document's front
matter and in a report under docs/sdlc/<STORY-ID>/reports/. Both come from this
log (via scripts/tool_usage.py), not from the agent's memory, so they show what
actually ran.

One JSON line per call: time (UTC), session id, tool name and a short target.
The target is deliberately short so secrets in commands are not copied into the
log: for shell commands only the first two words are kept.

Tagging: a call made by a subagent carries its `agent_type` and `agent_id`. A call
made while a pipeline phase is running also carries `story`, `phase` and `run`.
`python scripts/tool_usage.py start` leaves a pending marker in
.claude/logs/active/; the first call this hook sees afterwards (the `start`
command itself) claims it for its session, and every later call of that session,
subagents included, is tagged with it until `tool_usage.py finish` removes it.

The guard hooks use `record()` too, to log the calls they block.

The hook never blocks anything; on any error it exits 0 silently.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

LOG_REL = Path(".claude") / "logs" / "tool-usage.jsonl"
ACTIVE_REL = LOG_REL.parent / "active"

# Bookkeeping events Claude Code reports as tool calls; they are not work.
SKIP_TOOLS = {"SubagentHandback"}

DIR_CHANGES = {"cd", "pushd", "set-location", "sl", "chdir"}


def _words(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def _git_args(args: list[str]) -> list[str]:
    """Drop git's global options (-C dir, -c key=value, --no-pager, ...)."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-C", "-c") else 1
    return args[i:]


def _shell_target(command: str) -> str:
    """First two words of the first command that isn't a directory change."""
    for segment in re.split(r"&&|\|\||;|\n", command):
        words = _words(segment.strip())
        if words and words[0].lower() not in DIR_CHANGES:
            if words[0].lower() in ("git", "git.exe"):
                words = [words[0]] + _git_args(words[1:])
            return " ".join(words[:2])
    return ""


def _relative(path: str, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return Path(path).name


def target_for(tool: str, tool_input: dict, root: Path) -> str:
    if tool in ("Bash", "PowerShell"):
        return _shell_target(tool_input.get("command", ""))
    for key in ("file_path", "notebook_path"):
        if tool_input.get(key):
            return _relative(tool_input[key], root)
    if tool in ("Grep", "Glob"):
        return str(tool_input.get("pattern", ""))[:80]
    if tool == "AskUserQuestion":
        return f"{len(tool_input.get('questions', []))} question(s)"
    if tool == "Skill":
        return str(tool_input.get("skill", ""))
    if tool == "Agent":
        return str(tool_input.get("subagent_type") or tool_input.get("description", ""))[:80]
    return ""


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def phase_tags(root: Path, session: str) -> dict:
    """`story`, `phase` and `run` of the pipeline phase this session is running."""
    active = root / ACTIVE_REL
    if not session or not active.is_dir():
        return {}
    mine = active / (re.sub(r"[^\w-]", "_", session) + ".json")
    current = _read_json(mine)
    for pending in sorted(active.glob("pending-*.json")):
        new = _read_json(pending)
        try:
            pending.unlink()  # whoever removes it owns it
        except OSError:
            continue
        if not new.get("phase") or not new.get("run"):
            continue
        same_phase = current.get("phase") == new["phase"]
        story_fits = not current.get("story") or not new.get("story") or current["story"] == new["story"]
        if current.get("run") and same_phase and story_fits:
            # Same phase restarted (e.g. once the story ID is known): keep one run.
            new = {**new, "run": current["run"], "story": new.get("story") or current.get("story")}
        current = new
        mine.write_text(json.dumps(current), encoding="utf-8")
    return {k: current[k] for k in ("story", "phase", "run") if current.get(k)}


def record(payload: dict, root: Path, extra: dict | None = None) -> None:
    """Append one log line for a tool call described by a hook payload."""
    tool = payload.get("tool_name", "")
    session = payload.get("session_id", "")
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session": session,
        "tool": tool,
        "target": target_for(tool, payload.get("tool_input") or {}, root),
    }
    # Set by Claude Code when a subagent made the call; absent in the main conversation.
    for key in ("agent_type", "agent_id"):
        if payload.get(key):
            entry[key] = payload[key]
    entry.update(phase_tags(root, session))
    entry.update(extra or {})
    log = root / LOG_REL
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def project_root(payload: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if payload.get("tool_name") not in SKIP_TOOLS:
            record(payload, project_root(payload))
    except Exception:  # never get in the way of the tool call
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
