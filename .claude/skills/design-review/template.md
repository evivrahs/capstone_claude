---
story_id: <STORY-ID>
title: "<Story title>"
phase: design-review
status: Draft                  # Draft | Approved
version: "1.0"
inputs:                        # the approved documents this review looked at
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
verdict: "<Ready | Ready with minor changes | Not ready>"
blockers: <n>
majors: <n>
minors: <n>
notes: <n>
prepared_by: Design review agent (/design-review skill)
model: <your model ID, e.g. claude-opus-5-5>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Design review: <STORY-ID> — <Story title>

## 1. Verdict

**<Ready | Ready with minor changes | Not ready>.** <2–4 sentences: the overall
judgement and the few findings that decide it.>

| Blocker | Major | Minor | Note |
| --- | --- | --- | --- |
| <n> | <n> | <n> | <n> |

## 2. Scope

- **Reviewed**: `02-architecture/architecture.md` v<version>, against
  `01-requirements/requirements.md` v<version>.
- **Also looked at**: <source story, code, other files; or "None">.
- **Not reviewed**: <anything out of scope, and why; or "None">.

## 3. Traceability check

Output of `python scripts/trace_check.py <STORY-ID>`, unchanged:

```
<output>
```

<One or two sentences on what the gaps mean; each real gap is a finding below.>

## 4. Findings

| ID | Severity | Area | Where | Finding | Recommendation |
| --- | --- | --- | --- | --- | --- |
| DR-1 | Blocker / Major / Minor / Note | <checklist area> | <section, C-n / IF-n / DD-n> | <what is wrong> | <what would fix it> |

## 5. Blocker and major findings in detail

### DR-1: <short title> (<severity>)

- **Where**: <section and IDs in the architecture>
- **Evidence**: <brief quote or reference to the architecture and the requirement>
- **Why it matters**: <the requirement, risk or failure it leads to>
- **Recommendation**: <the concrete change>

## 6. Strengths

- <something the design does well and should keep>

## 7. Review checklist

| # | Area | Result |
| --- | --- | --- |
| 1 | Requirements fidelity | Pass / Findings DR-n / N/A (reason) |
| 2 | Traceability | |
| 3 | Internal consistency | |
| 4 | Security and privacy | |
| 5 | Non-functional requirements | |
| 6 | Errors and resilience | |
| 7 | Data | |
| 8 | Testability | |
| 9 | Operability | |
| 10 | Simplicity and fit | |
| 11 | Decisions, risks and open questions | |
| 12 | Work outline | |

## 8. Open questions

| ID | Question | Impact | Owner |
| --- | --- | --- | --- |
| OQ-1 | <question the review could not settle> | <what it affects> | <who should answer> |

## 9. Earlier findings

<For a re-review: each earlier DR-n and whether it is resolved, open or obsolete in
this version of the architecture. "None" for a first review.>

## 10. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Review of architecture v<version> | Design review agent |
