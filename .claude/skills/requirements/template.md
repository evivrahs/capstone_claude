---
story_id: <STORY-ID>
title: "<Story title>"
phase: requirements
status: Draft                  # Draft | Approved
version: "1.0"
source: "<01-requirements/source/<file>, or 01-requirements/source/story.md for pasted text>"
original_source: "<path or location the story was read from>"
inputs: []                     # earlier phases' documents this one is based on; none for requirements
prepared_by: Requirements agent (/requirements skill)
model: <your model ID, e.g. claude-opus-5-5>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Requirements: <STORY-ID> — <Story title>

## 1. Summary

<2–4 sentences: who needs what, and why. The business value.>

## 2. Source story

> <The original story text, verbatim, including any acceptance criteria it had.>

## 3. Scope

### In scope

- <item>

### Out of scope

- <item, with the reason or the story it moves to if known>

## 4. Actors and permissions

| Actor | Description | Permissions |
| --- | --- | --- |
| <actor> | <who they are> | <what they may do> |

## 5. Functional requirements

| ID | Requirement | Priority | Source |
| --- | --- | --- | --- |
| FR-1 | The system must … | Must | Story / Q1 / Assumption A1 / Repo |

## 6. Business rules and validation

| ID | Rule | Source |
| --- | --- | --- |
| BR-1 | <rule> | <source> |

## 7. Data

<Entities and fields involved, formats, retention, data migration. "None" if not applicable.>

## 8. Error handling

| Situation | Expected behaviour | Related FR |
| --- | --- | --- |
| <failure> | <what the user/system sees and does> | FR-n |

## 9. Non-functional requirements

| ID | Category | Requirement | Target |
| --- | --- | --- | --- |
| NFR-1 | Performance / Security / Accessibility / … | <requirement> | <measurable target> |

## 10. Integrations and dependencies

- <external system, API, team or story this depends on>

## 11. Acceptance criteria

### AC-1: <name> (verifies FR-1)

- **Given** <context>
- **When** <action>
- **Then** <observable outcome>

## 12. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A1 | <assumption> | <user said "decide for me" on Qn / industry default / …> |

## 13. Open questions

| ID | Question | Impact | Owner |
| --- | --- | --- | --- |
| OQ-1 | <question> | <what it blocks> | <who should answer> |

## 14. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | <question asked> | <answer given> | <user / "decide for me" → A1 / skipped → OQ-1> |

## 15. Traceability

| FR | Acceptance criteria | Business rules | NFRs |
| --- | --- | --- | --- |
| FR-1 | AC-1 | BR-1 | NFR-1 |

## 16. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Initial draft from <source> | Requirements agent |
