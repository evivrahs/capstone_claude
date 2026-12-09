---
story_id: <STORY-ID>
title: "<Story title>"
phase: verify
status: Draft                  # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v<version>"
  - "02-architecture/architecture.md v<version>"
  - "03-design-review/design-review.md v<version>"
  - "04-implementation-plan/implementation-plan.md v<version>"
  - "05-implementation/implementation.md v<version>"
  - "06-review/code-review.md v<version>"
verified_commit: "<short hash>"
verdict: "<Verified | Verified with exceptions | Not verified>"
ac_pass: <n>
ac_fail: <n>
ac_not_verified: <n>
defects: <n>
prepared_by: Verification agent (/verify skill)
model: <your model ID>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Verification report: <STORY-ID> — <Story title>

## 1. Verdict

**<Verified | Verified with exceptions | Not verified>.** <2–4 sentences.>

| ACs pass | ACs fail | ACs not verified | Defects |
| --- | --- | --- | --- |
| <n> | <n> | <n> | <n> |

## 2. Environment

| Item | Value |
| --- | --- |
| Commit | `<hash>` on `sdlc/<STORY-ID>` |
| OS, language | <e.g. Windows 11, Python 3.11.9> |
| Set-up | <commands used> |
| Test doubles and credentials | <what was mocked; which credentials were present (names only)> |

## 3. Test runs

| Run | Command | Result |
| --- | --- | --- |
| Full suite | `<command>` | <passed / failed / skipped> |
| AC test coverage | `python scripts/trace_check.py <STORY-ID> --tests shop/` | <result> |

```
<failing and skipped tests, and trace_check output>
```

## 4. Acceptance criteria

| AC | Criterion (short) | Result | Evidence |
| --- | --- | --- | --- |
| AC-1 | <…> | Pass / Fail / Not verified | <test names, or check in 07-verify/checks/, or reason> |

## 5. Business rules

| BR | Rule (short) | Result | Evidence |
| --- | --- | --- | --- |
| BR-1 | <…> | Pass / Fail / Not verified | <…> |

## 6. Non-functional requirements

| NFR | Target | Result | Evidence |
| --- | --- | --- | --- |
| NFR-1 | <…> | Pass / Fail / Not verified | <measurement or reason> |

## 7. Defects

| ID | Severity | Breaks | Steps to reproduce | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- | --- |
| VD-1 | Blocker / Major / Minor | AC-<n> | <…> | <…> | <…> | Open / Fixed |

## 8. Open code review findings

<Blocker and Major CR-n findings still open, and whether verification confirmed
them. "None" if there are none.>

## 9. Not verified, and how to verify

<Each Not verified item: why, and the check that would settle it.>

## 10. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Verification of <hash> | Verification agent |
