#!/usr/bin/env python3
"""Summarise the tools a pipeline phase used, from .claude/logs/tool-usage.jsonl.

The log is written by the .claude/hooks/log_tool_use.py hook. A phase:

  1. runs  `python scripts/tool_usage.py start`   at its beginning and keeps
     the timestamp it prints;
  2. runs  `python scripts/tool_usage.py summary --since <timestamp>`  at the
     approval step and pastes the YAML it prints into the document's front matter.

The summary counts only the session that ran the `start` command, so other
Claude Code sessions working in the same repository are not mixed in. Subagents
log under their parent's session, tagged with their agent type, so each line of
the summary says who made the calls: a phase agent or the orchestrator. Calls made
after the summary (e.g. the commit itself) are not included.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LOG = Path(__file__).resolve().parents[1] / ".claude" / "logs" / "tool-usage.jsonl"
MAX_TARGETS = 5


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load(log: Path, since: str) -> list[dict]:
    """Entries at or after `since`, limited to the session that logged first."""
    if not log.is_file():
        return []
    start = _parse_ts(since)
    entries = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
            if _parse_ts(entry["ts"]) >= start:
                entries.append(entry)
        except (ValueError, KeyError):
            continue
    if not entries:
        return []
    # The first entry after `since` is the `start` call itself: its session is the phase's.
    session = entries[0].get("session")
    return [e for e in entries if e.get("session") == session]


MAIN = "orchestrator"  # calls made in the main conversation rather than by a subagent


def summarise(entries: list[dict]) -> "OrderedDict[tuple[str, str], dict]":
    """Count calls per (who, tool); `who` is the subagent type or MAIN."""
    tools: "OrderedDict[tuple[str, str], dict]" = OrderedDict()
    for e in entries:
        key = (e.get("agent_type") or MAIN, e["tool"])
        t = tools.setdefault(key, {"calls": 0, "targets": []})
        t["calls"] += 1
        target = (e.get("target") or "").strip()
        if target and target not in t["targets"]:
            t["targets"].append(target)
    return tools


def _yaml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # a JSON string is a valid YAML string


def to_yaml(tools: "OrderedDict[str, dict]", source: str = "tool-usage log") -> str:
    lines = [f"tools_used_source: {_yaml_str(source)}"]
    if not tools:
        return "\n".join(lines + ["tools_used: []"]) + "\n"
    lines.append("tools_used:")
    for (who, name), info in tools.items():
        lines.append(f"  - by: {who}")
        lines.append(f"    tool: {name}")
        lines.append(f"    calls: {info['calls']}")
        targets = info["targets"]
        if targets:
            shown = targets[:MAX_TARGETS]
            more = len(targets) - len(shown)
            text = ", ".join(shown) + (f" (+{more} more)" if more else "")
            lines.append(f"    used_for: {_yaml_str(text)}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("start", help="print the current UTC timestamp to mark a phase start")
    s = sub.add_parser("summary", help="print the tools_used YAML for front matter")
    s.add_argument("--since", required=True, help="timestamp printed by `start`")
    s.add_argument("--log", type=Path, default=DEFAULT_LOG)
    args = parser.parse_args(argv)

    if args.cmd == "start":
        print(now())
        return 0
    try:
        _parse_ts(args.since)
    except ValueError:
        print(f"error: --since is not an ISO timestamp: {args.since}", file=sys.stderr)
        return 1
    entries = load(args.log, args.since)
    if not entries:
        print(
            "error: no tool calls logged since that time. Is the log_tool_use.py hook "
            "registered in .claude/settings.json?",
            file=sys.stderr,
        )
        return 1
    sys.stdout.write(to_yaml(summarise(entries)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
