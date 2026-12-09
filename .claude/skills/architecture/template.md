---
story_id: <STORY-ID>
title: "<Story title>"
phase: architecture
status: Draft                  # Draft | Approved
version: "1.0"
inputs:                        # approved documents this design is based on
  - "01-requirements/requirements.md v<version>"
prepared_by: Architecture agent (/architecture skill)
model: <your model ID, e.g. claude-opus-5-5>
approved_by: null
approved_on: null              # YYYY-MM-DD
open_questions: <n>
tools_used_source: "tool-usage log"
tools_used: []                 # filled in at the approval step from scripts/tool_usage.py
---

# Architecture: <STORY-ID> — <Story title>

## 1. Summary

<3–5 sentences: what will be built, where it lives, and the main design choices.>

## 2. Context

<What the design must fit into: stack, code organisation, patterns to follow, existing
entities/APIs/integrations it reuses, and how tests run. List the files you looked at.
If there is no application code to build on, say so.>

## 3. Architecture overview

```mermaid
flowchart LR
    A[<actor or client>] --> B[<component>]
```

<A few sentences explaining the diagram.>

## 4. Components

| ID | Component | New / changed | Responsibility | Location (module / path) |
| --- | --- | --- | --- | --- |
| C-1 | <name> | New | <single responsibility> | <path> |

## 5. Data model

<Entities, fields, types, keys, indexes, constraints, retention. A Mermaid erDiagram
when there is more than one entity.>

### Migrations

<Schema changes, their order, and what happens to existing data. "None" if not applicable.>

## 6. Interfaces

### IF-1: <METHOD /path, event name, or screen> (implements FR-n)

- **Caller / auth**: <who calls it; authentication and authorisation>
- **Request**: <fields and validation>
- **Response**: <fields>
- **Errors**: <code → situation>

## 7. Key flows

### <Flow name> (FR-n)

```mermaid
sequenceDiagram
    participant U as <actor>
    participant S as <component>
    U->>S: <action>
    S-->>U: <result>
```

<Main failure paths of this flow, in a sentence or a second diagram.>

## 8. Business rules

| Rule | Enforced where | How |
| --- | --- | --- |
| BR-1 | <client / API / database> | <mechanism> |

## 9. Security and privacy

<Authentication and authorisation per interface; personal or payment data handling;
secrets; input validation; audit logging; compliance scope.>

## 10. Non-functional requirements

| NFR | Target | How the design meets it |
| --- | --- | --- |
| NFR-1 | <target from the requirements> | <mechanism> |

## 11. Error handling

| Situation (from the requirements) | Detected by | Handling and what the user sees | Related |
| --- | --- | --- | --- |
| <failure> | <component> | <behaviour; retries; idempotency> | FR-n, IF-n |

## 12. Observability

<Logs, metrics and alerts the change adds. "None" if not applicable.>

## 13. Design decisions

| ID | Decision | Options considered | Why | Source |
| --- | --- | --- | --- | --- |
| DD-1 | <decision> | <option A; option B> | <reason> | <FR-n / Qn / codebase / A-n / decided for the user on Qn> |

## 14. Testing approach

| AC | Test level | How it will be verified |
| --- | --- | --- |
| AC-1 | Unit / Integration / End to end | <scenario, test data, test doubles> |

## 15. Rollout

<Feature flags, migration order, backward compatibility, rollback plan.>

## 16. Work outline

<Coarse and ordered; phase 4, implementation planning, turns it into a detailed plan.>

| ID | Work item | Delivers | Depends on |
| --- | --- | --- | --- |
| T-1 | <piece of work> | C-n, IF-n, FR-n | — |

## 17. Risks

| ID | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| R-1 | <risk, including open questions carried over from the requirements> | <impact> | <mitigation> |

## 18. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A-1 | <assumption> | <user said "decide for me" on Qn / codebase convention / industry default> |

## 19. Open questions

| ID | Question | Impact | Owner |
| --- | --- | --- | --- |
| OQ-1 | <question> | <what it blocks> | <who should answer> |

## 20. Issues found in the requirements

| Requirement | Issue | Effect on the design |
| --- | --- | --- |
| <FR-n / NFR-n / …> | <contradiction, infeasibility or ambiguity> | <what was assumed until it's resolved> |

## 21. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | <question asked> | <answer given> | <user / "decide for me" → DD-n / skipped → OQ-n> |

## 22. Traceability

| Requirement | Components | Interfaces | Decisions | Tasks | Tests (AC) |
| --- | --- | --- | --- | --- | --- |
| FR-1 | C-1 | IF-1 | DD-1 | T-1 | AC-1 |
| NFR-1 | C-1 | — | DD-2 | T-2 | AC-3 |

## 23. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | <YYYY-MM-DD> | Initial draft from requirements v<version> | Architecture agent |
