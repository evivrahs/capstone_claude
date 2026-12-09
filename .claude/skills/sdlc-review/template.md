---
story_id: <STORY-ID>
title: "<Story title>"
phase: review
status: Draft                  # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
  - "03-design-review/design-review.md v<version>"
  - "04-implementation-plan/implementation-plan.md v<version>"
  - "05-implementation/implementation.md v<version>"
reviewed_commit: "<short hash>"
verdict: "<Ready | Ready with minor changes | Not ready>"
blockers: <n>
majors: <n>
minors: <n>
notes: <n>
prepared_by: Code review agent (/sdlc-review skill)
model: <your model ID>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Code review: <STORY-ID> — <Story title>

## 1. Verdict

**<Ready | Ready with minor changes | Not ready>.** <2–4 sentences: the overall
judgement and the findings that decide it.>

| Blocker | Major | Minor | Note |
| --- | --- | --- | --- |
| <n> | <n> | <n> | <n> |

## 2. Scope

- **Reviewed**: `<n>` files under `shop/` at commit `<hash>` (`git diff main...<hash> -- shop/`),
  implementation v<version>.
- **Not reviewed**: <anything out of scope and why; or "None">.

## 3. Automated checks

| Check | Command | Result |
| --- | --- | --- |
| Tests | `<command>` | <passed / failed / skipped> |
| AC test coverage | `python scripts/trace_check.py <STORY-ID> --tests shop/` | <ACs without a test, or "all covered"> |
| <linter, if the plan names one> | `<command>` | <result> |

```
<failing or skipped tests, and trace_check output>
```

## 4. Findings

| ID | Severity | Area | Where | Finding | Fix |
| --- | --- | --- | --- | --- | --- |
| CR-1 | Blocker / Major / Minor / Note | <checklist area> | `shop/<file>:<line>` | <what is wrong> | <the fix> |

## 5. Blocker and major findings in detail

### CR-1: <short title> (<severity>)

- **Where**: `shop/<file>:<line>`
- **Evidence**: <short code quote>
- **Why it matters**: <requirement, risk or failure>
- **Fix**: <concrete change>

## 6. Strengths

- <something the code does well and should keep>

## 7. Review checklist

| # | Area | Result |
| --- | --- | --- |
| 1 | Correctness | Pass / Findings CR-n / N/A (reason) |
| 2 | Conformance to architecture and plan | |
| 3 | Security | |
| 4 | Errors and resilience | |
| 5 | Data and concurrency | |
| 6 | Tests | |
| 7 | Readability and maintainability | |
| 8 | Performance | |
| 9 | Configuration and operations | |
| 10 | Repository hygiene | |

## 8. Earlier findings

<For a re-review: each earlier CR-n and whether it is resolved, open or obsolete.
"None" for a first review.>

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Review of implementation v<version> at <hash> | Code review agent |
