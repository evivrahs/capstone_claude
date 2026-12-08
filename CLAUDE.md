# SDLC agentic pipeline

This repository is an agentic software delivery pipeline built on Claude Code skills.
A user story moves through phases, from requirements to pull request. Each phase is a
skill in `.claude/skills/<phase>/`, writes its output to `docs/sdlc/<STORY-ID>/`, and
stops at a human approval gate before anything is committed.

## Phases

| # | Phase | Skill | Output | Status |
| --- | --- | --- | --- | --- |
| 1 | Requirements | `/requirements <story file>` | `requirements.md` | Implemented |
| 2 | Design | `/design <STORY-ID>` | `design.md` | Planned |
| 3 | Implementation | `/implement <STORY-ID>` | code + unit tests | Planned |
| 4 | Testing | `/test <STORY-ID>` | `test-report.md` | Planned |
| 5 | Pull request | `/pr <STORY-ID>` | pull request | Planned |

## Conventions for every phase

- One branch per story: `sdlc/<STORY-ID>`. Phase 1 creates it.
- Each phase reads the approved outputs of the earlier phases from
  `docs/sdlc/<STORY-ID>/` and must not contradict them; if it has to, it raises the
  conflict with the user instead of silently changing course.
- Human in the loop: questions and approvals go through `AskUserQuestion`. Nothing is
  committed without an explicit "approve" in the same run, and only the phase's own
  files are staged. No phase pushes except the pull request phase.
- Requirement IDs (`FR-n`, `NFR-n`, `AC-n`, `BR-n`) are stable once approved; later
  phases reference them for traceability.

## Guardrail hook

`.claude/hooks/guard_remote.py` runs before every Bash/PowerShell command
(registered in `.claude/settings.json`). It blocks commands that change remote state
(`git push`, `gh pr create`/`merge`, `gh` issue/repo/release writes, `gh api` write
calls) unless the pull request phase's gate is met:

- the current branch is `sdlc/<STORY-ID>`, and
- `requirements.md`, `design.md` and `test-report.md` in `docs/sdlc/<STORY-ID>/` are
  committed, unchanged and marked `| Status | Approved |`.

Only a human can override it, by starting Claude Code with `SDLC_ALLOW_REMOTE=1`.
When a phase is added or renamed, update `REQUIRED_APPROVED` in the hook.
If the hook blocks a command, report it to the user; never work around it.

## Story sources

- Word (`.docx`), Markdown and text files are read with `scripts/read_story.py`
  (standard library only).
- Jira and Confluence are not connected yet. Export the issue or page to Word, or
  paste its text.

## Development

- Python 3.10+, standard library only for scripts.
- Tests: `python -m unittest discover tests`
- `samples/` holds example stories for trying the pipeline.
