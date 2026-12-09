"""Shared helpers for the SDLC pipeline: pipeline config and document front matter.

Used by scripts/sdlc_status.py and the .claude/hooks/guard_remote.py hook.
Standard library only.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONFIG_REL = Path(".claude") / "sdlc-pipeline.json"


class PipelineConfigError(Exception):
    """The pipeline config is missing or invalid."""


def load_pipeline(root: Path = REPO) -> dict:
    path = root / CONFIG_REL
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        phases = config["phases"]
        for p in phases:
            for key in ("id", "number", "folder", "document", "agent"):
                if key not in p:
                    raise KeyError(f"phase {p.get('id', '?')} has no '{key}'")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PipelineConfigError(f"cannot read {CONFIG_REL.as_posix()}: {exc}") from exc
    config.setdefault("branch_prefix", "sdlc/")
    config.setdefault("docs_root", "docs/sdlc")
    config.setdefault("reports_folder", "reports")
    return config


def document_path(config: dict, story: str, phase: dict) -> str:
    """Repository-relative path of a phase's main document, with forward slashes."""
    return f"{config['docs_root']}/{story}/{phase['folder']}/{phase['document']}"


def find_phase(config: dict, phase_id: str) -> dict:
    """The phase with this id; PipelineConfigError if there is none."""
    for p in config["phases"]:
        if p["id"] == phase_id:
            return p
    known = ", ".join(p["id"] for p in config["phases"])
    raise PipelineConfigError(f"unknown phase '{phase_id}' (known: {known})")


def reports_dir(config: dict, story: str) -> str:
    """Repository-relative folder of a story's tool-usage reports."""
    return f"{config['docs_root']}/{story}/{config['reports_folder']}"


def report_path(config: dict, story: str, phase: dict) -> str:
    """Repository-relative path of a phase's tool-usage report."""
    return f"{reports_dir(config, story)}/{phase['folder']}.md"


def front_matter(text: str) -> dict[str, str]:
    """Top-level `key: value` pairs of a document's YAML front matter.

    Nested values (lists, mappings) are returned as empty strings; only the
    top-level scalars matter to the pipeline (status, version, approved_by, ...).
    """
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
