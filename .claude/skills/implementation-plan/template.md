---
story_id: <STORY-ID>
title: "<Story title>"
phase: implementation-plan
status: Draft                  # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
  - "03-design-review/design-review.md v<version>"
tasks: <n>
milestones: <n>
prepared_by: Planning agent (/implementation-plan skill)
model: <your model ID>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Implementation plan: <STORY-ID> — <Story title>

## 1. Summary

<3–5 sentences: what gets built, in how many milestones, and what is runnable at
the end of each.>

## 2. Environment and commands

| Item | Value |
| --- | --- |
| Code location | <e.g. `shop/`> |
| Language and versions | <e.g. Python 3.11> |
| Install | <one command> |
| Run tests | <one command, e.g. `python -m pytest shop/tests`> |
| Run the app | <one command> |
| Test doubles | <what replaces each external service in tests> |
| Environment variables | <name — required/optional — purpose; no values> |

## 3. Milestones

| Milestone | Tasks | Runnable result |
| --- | --- | --- |
| M1 | IT-1 to IT-<n> | <what works at the end> |

## 4. Tasks

| ID | Task | Implements | Delivers | Depends on |
| --- | --- | --- | --- | --- |
| IT-1 | <short title> | T-<n>, C-<n>, IF-<n> | FR-<n>, BR-<n>, AC-<n> | — |

### IT-1: <short title>

- **Files**: <paths created or changed>
- **Steps**: <what to do, briefly>
- **Tests**: <test file — what it checks>
- **Definition of done**: <checkable condition>

## 5. Test plan

| AC | Test (file :: name or description) | Level | Task |
| --- | --- | --- | --- |
| AC-1 | <test> | Unit / Integration / End-to-end / Manual | IT-<n> |

## 6. Design review findings

| Finding | Severity | Addressed by | Note |
| --- | --- | --- | --- |
| DR-<n> | <severity> | IT-<n> / Not addressed | <how, or why not> |

## 7. Traceability check

Output of `python scripts/trace_check.py <STORY-ID> --plan`:

```
<output>
```

## 8. Risks and open questions

| ID | Risk or question | Impact | Mitigation or owner |
| --- | --- | --- | --- |
| OQ-1 | <…> | <…> | <…> |

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | First plan | Planning agent |
