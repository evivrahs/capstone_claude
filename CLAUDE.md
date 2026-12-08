# SDLC agentic pipeline

This repository is an agentic software delivery pipeline built on Claude Code skills.
A user story moves through phases, from requirements to pull request. Each phase is a
skill in `.claude/skills/<phase>/`, writes its output to its own folder under
`docs/sdlc/<STORY-ID>/`, and stops at a human approval gate before anything is
committed.

## Phases

| # | Phase | Skill | Phase folder and main document | Status |
| --- | --- | --- | --- | --- |
| 1 | Requirements | `/requirements <story file>` | `01-requirements/requirements.md` | Implemented |
| 2 | Design | `/design <STORY-ID>` | `02-design/design.md` | Planned |
| 3 | Implementation | `/implement <STORY-ID>` | `03-implementation/` (+ code and unit tests) | Planned |
| 4 | Testing | `/test <STORY-ID>` | `04-testing/test-report.md` | Planned |
| 5 | Pull request | `/pr <STORY-ID>` | `05-pull-request/` (+ the pull request) | Planned |

## Story folder layout

```
docs/sdlc/<STORY-ID>/
├── 01-requirements/
│   ├── requirements.md
│   └── source/            # unchanged copy of the story the phase started from
├── 02-design/
├── 03-implementation/
├── 04-testing/
└── 05-pull-request/
```

A phase writes only inside its own folder (implementation also changes the code).
Supporting files, such as diagrams or source copies, go next to the main document.

## Phase document front matter

Every phase's main document starts with YAML front matter. This is the single place
for its status and approval details; don't repeat them in the body.

```yaml
---
story_id: SHOP-142
title: "Save payment cards for faster checkout"
phase: requirements
status: Approved               # Draft | Approved
version: "1.1"
source: "01-requirements/source/SHOP-142-saved-cards.docx"
original_source: "samples/SHOP-142-saved-cards.docx"
prepared_by: Requirements agent (/requirements skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-08
open_questions: 3
tools_used_source: "tool-usage log"
tools_used:
  - tool: Bash
    calls: 2
    used_for: "python scripts/tool_usage.py, python scripts/read_story.py"
---
```

- `status`, `approved_by` and `approved_on` change only at the approval gate, after
  the user picks "Approve". A revision bumps `version` and sets `status` back to Draft.
- `tools_used` comes from `scripts/tool_usage.py`, never from the agent's memory.

## Conventions for every phase

- One branch per story: `sdlc/<STORY-ID>`. Phase 1 creates it.
- Each phase reads the approved documents of the earlier phases and must not
  contradict them; if it has to, it raises the conflict with the user instead of
  silently changing course.
- Human in the loop: questions and approvals go through `AskUserQuestion`. Nothing is
  committed without an explicit "approve" in the same run, and only the phase's own
  files are staged. No phase pushes except the pull request phase.
- Requirement IDs (`FR-n`, `NFR-n`, `AC-n`, `BR-n`) are stable once approved; later
  phases reference them for traceability.
- Each phase runs `python scripts/tool_usage.py start` first, and at its approval
  step puts the output of `python scripts/tool_usage.py summary --since <start>`
  into its front matter.

## Hooks

Registered in `.claude/settings.json`:

- **`.claude/hooks/guard_remote.py`** (before every Bash/PowerShell command) blocks
  commands that change remote state (`git push`, `gh pr create`/`merge`, `gh`
  issue/repo/release writes, `gh api` write calls) unless the pull request phase's
  gate is met: the branch is `sdlc/<STORY-ID>`, and the documents listed in
  `REQUIRED_APPROVED` (`01-requirements/requirements.md`, `02-design/design.md`,
  `04-testing/test-report.md`) are committed, unchanged and have `status: Approved`
  in their front matter. Only a human can override it, by starting Claude Code with
  `SDLC_ALLOW_REMOTE=1`. When a phase is added or renamed, update
  `REQUIRED_APPROVED`. If the hook blocks a command, report it to the user; never
  work around it.
- **`.claude/hooks/log_tool_use.py`** (after every tool call) appends the tool name
  and a short target to `.claude/logs/tool-usage.jsonl` (git-ignored). For shell
  commands it keeps only the first two words, so secrets aren't copied into the log.

## Story sources

- Word (`.docx`), Markdown and text files are read with `scripts/read_story.py`
  (standard library only).
- Jira and Confluence are not connected yet. Export the issue or page to Word, or
  paste its text.

## Development

- Python 3.10+, standard library only for scripts and hooks.
- Tests: `python -m unittest discover tests`
- `samples/` holds example stories for trying the pipeline.
