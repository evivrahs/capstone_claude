---
story_id: <STORY-ID>
title: "<Story title>"
phase: implementation
status: Draft                  # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
  - "03-design-review/design-review.md v<version>"
  - "04-implementation-plan/implementation-plan.md v<version>"
tasks_done: "<n>/<total>"
files_changed: <n>
tests_passed: <n>
tests_failed: <n>
tests_skipped: <n>
prepared_by: Implementation agent (/implement skill)
model: <your model ID>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Implementation: <STORY-ID> — <Story title>

## 1. Summary

<3–5 sentences: what was built, how much of the plan is done, and the test result.>

## 2. How to run

| Step | Command |
| --- | --- |
| Install | <command> |
| Run tests | <command> |
| Run the app | <command> |
| Environment variables | <names only; which are optional> |

## 3. Task log

| Task | Status | Files | Tests | Notes |
| --- | --- | --- | --- | --- |
| IT-1 | Done / Partial / Not done | <paths> | <test files> | <deviation or note> |

## 4. Files changed

| File | Change | Task |
| --- | --- | --- |
| shop/<path> | Added / Changed / Deleted | IT-<n> |

## 5. Test results

Command: `<test command>`

```
<summary line, and the names of any failing or skipped tests>
```

### Acceptance criteria and their tests

Output of `python scripts/trace_check.py <STORY-ID> --tests shop/`:

```
<output>
```

| AC | Tests | Result |
| --- | --- | --- |
| AC-1 | <file :: test> | Pass / Fail / Skipped |

## 6. Deviations from the plan

| Task | Deviation | Reason |
| --- | --- | --- |
| None | | |

## 7. Review findings fixed

<For a revision: each finding (CR-n, VD-n) and how it was fixed. "None" for the
first version.>

## 8. Known issues and limitations

<What doesn't work yet, what was skipped and why. "None" if there is nothing.>

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | First implementation | Implementation agent |
