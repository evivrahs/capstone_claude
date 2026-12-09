---
story_id: <STORY-ID>
title: "<Story title>"
phase: pull-request
status: Draft                  # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
  - "03-design-review/design-review.md v<version>"
  - "04-implementation-plan/implementation-plan.md v<version>"
  - "05-implementation/implementation.md v<version>"
  - "06-review/code-review.md v<version>"
  - "07-verify/verification-report.md v<version>"
pr_title: "<STORY-ID>: <story title>"
head: "sdlc/<STORY-ID>"
base: "main"
prepared_by: Pull request agent (/pull-request skill)
model: <your model ID>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Pull request: <STORY-ID> — <Story title>

The text between the markers below is the pull request description, exactly as it
will appear on GitHub.

<!-- pr-body -->
## Summary

- <what the story delivers>

## What changed

- <main components and files>

## How it was verified

- Tests: `<command>`: <passed / failed / skipped>
- Acceptance criteria: <n> pass, <n> fail, <n> not verified
- Verification verdict: <verdict>

## Pipeline record

| # | Phase | Document | Version | Approved | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | Requirements | `docs/sdlc/<STORY-ID>/01-requirements/requirements.md` | <v> | <name, date> | |
| 2 | Architecture | `…/02-architecture/architecture.md` | <v> | <name, date> | |
| 3 | Design review | `…/03-design-review/design-review.md` | <v> | <name, date> | <verdict> |
| 4 | Implementation plan | `…/04-implementation-plan/implementation-plan.md` | <v> | <name, date> | |
| 5 | Implementation | `…/05-implementation/implementation.md` | <v> | <name, date> | |
| 6 | Code review | `…/06-review/code-review.md` | <v> | <name, date> | <verdict> |
| 7 | Verify | `…/07-verify/verification-report.md` | <v> | <name, date> | <verdict> |
| 8 | Pull request | this pull request | | | |

## Open items

- <open findings, not verified ACs/NFRs, open questions, known issues; or "None">

## Reviewer guide

- <where to start, and what deserves the closest look>

🤖 Generated with [Claude Code](https://claude.com/claude-code)
<!-- /pr-body -->

## Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Pull request text | Pull request agent |
