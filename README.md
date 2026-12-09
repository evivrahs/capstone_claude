# capstone_claude
SDLC agentic pipeline: takes a user story from requirements to a pull request with Claude Code, keeping a human in the loop for every approval. See [CLAUDE.md](CLAUDE.md) for the architecture, phases and conventions.

## Running the pipeline

In Claude Code, from the repository root:

```
/sdlc story/SHOP-151-order-delivery-note.docx   # start a new story
/sdlc SHOP-151                                  # continue a story (next phase)
/sdlc status SHOP-151                           # where is it?
```

The `/sdlc` orchestrator runs one phase at a time. For each phase it starts that phase's agent, relays the agent's questions to you, and holds the approval gate. Only after you pick "Approve and commit" does it commit the phase folder on branch `sdlc/<STORY-ID>`, and it asks before starting the next phase. The branch collects every phase of the story and nothing is pushed in between: a hook blocks pushes and pull requests until phase 8, which opens one pull request for the whole story.

| # | Phase | Agent | Status |
| --- | --- | --- | --- |
| 1 | Requirements | `requirements-analyst` | Implemented |
| 2 | Architecture | `architect` | Implemented |
| 3 | Design review | `design-reviewer` | Implemented |
| 4 | Implementation planning | `planner` | Implemented |
| 5 | Implementation | `implementer` | Implemented |
| 6 | Review | `code-reviewer` | Implemented |
| 7 | Verify | `verifier` | Implemented |
| 8 | Pull request | `pr-author` | Implemented |

## Phase 1: Requirements

The requirements analyst:

1. Reads the story (`.docx`, `.md`, `.txt` or pasted text) with `scripts/read_story.py` and keeps an unchanged copy in the phase folder.
2. Checks it for gaps (actors, scope, rules, data, errors, integrations, non-functional needs, acceptance criteria) and prepares clarifying questions, up to three rounds. You answer them through the orchestrator: answer, let it decide (recorded as an assumption) or skip (recorded as an open question).
3. Writes `docs/sdlc/<STORY-ID>/01-requirements/requirements.md` with numbered FRs, NFRs and Given/When/Then acceptance criteria, plus a clarification log and traceability table. Its YAML front matter holds the status, approver, approval date, model and the tools used per agent (recorded by a hook, not from memory). On approval, a tool-usage report for the phase is written to `docs/sdlc/<STORY-ID>/reports/` and committed with it.

`/requirements <story file>` runs this phase on its own, without the orchestrator.

Jira and Confluence are not connected yet: export the issue or page to Word, or paste its text.

## Phase 2: Architecture

The architect starts only from approved, committed requirements. It:

1. Reads the requirements and studies the codebase: stack, structure, patterns to follow, and existing entities, APIs and integrations to reuse. If there's no application code to build on, it asks you for the stack instead of choosing one silently.
2. Works through architecture, data model, interfaces, key flows, business rules, security, NFRs, error handling, observability, testing approach, rollout and an work outline, and asks you about the trade-offs the requirements and code don't settle (up to three rounds, same answer options as phase 1).
3. Writes `docs/sdlc/<STORY-ID>/02-architecture/architecture.md`: components (`C-n`), interfaces (`IF-n`), design decisions (`DD-n`) with the options considered, Mermaid diagrams, a test approach per acceptance criterion and a work outline (`T-n`) that phase 4 turns into a detailed plan. A traceability table maps every FR and NFR to the design, so nothing is dropped.
4. Never edits the requirements. Problems it finds there are listed in the document and shown to you before approval, so you can reopen the requirements or go on.

As with phase 1, its front matter records the tools used, and approval writes `docs/sdlc/<STORY-ID>/reports/02-architecture.md` and updates `reports/README.md`. `/architecture <STORY-ID>` runs this phase on its own.

## Phase 3: Design review

A second agent, which didn't write the architecture, reviews it before anything is planned or built. The design reviewer:

1. Starts only from approved, committed requirements and architecture.
2. Runs `scripts/trace_check.py`, which finds by ID alone any requirement not traced, business rule never mentioned, acceptance criterion without a planned test, and ID cited but never defined.
3. Reviews the architecture against a 12-point checklist: requirements fidelity, traceability, consistency, security and privacy, NFRs, errors, data, testability, operability, simplicity, decisions and risks, and the work outline.
4. Writes `docs/sdlc/<STORY-ID>/03-design-review/design-review.md`: graded findings (`DR-n`: Blocker, Major, Minor, Note) with evidence and a recommendation each, and a verdict: Ready, Ready with minor changes, or Not ready.

It never changes the architecture. After you approve the review, you choose whether to reopen the architecture with the findings you pick, or go on. A revised architecture makes the review outdated, so it runs again to check the fixes. `/design-review <STORY-ID>` runs this phase on its own.

## Phase 4: Implementation planning

The planner turns the approved architecture and design review into `04-implementation-plan/implementation-plan.md`: small tasks (`IT-n`) in build order, each with its files, tests, dependencies and a definition of done; milestones that each end in something runnable; the exact install and test commands; a test for every acceptance criterion; and what happens to each design review finding. `scripts/trace_check.py <STORY-ID> --plan` checks that every component, interface, work item, AC and finding is covered. It writes no code.

## Phase 5: Implementation

The implementer builds the plan task by task in `shop/`, with tests that name the ACs they check, runs the suite, and records the tasks done, files changed, test results, deviations and known issues in `05-implementation/implementation.md`. It can write only in `shop/` and its phase folder, and can't commit; at approval the gate commits the code with the document (`feat(implementation): ...`). Generated files (virtual environments, caches, `.env`) are git-ignored.

## Phase 6: Code review

A second agent reviews the committed code (`git diff main...HEAD -- shop/`) against the requirements, architecture and plan: it runs the tests and `trace_check.py --tests shop/`, works through a 10-point checklist (correctness, conformance, security, errors, data and concurrency, tests, readability, performance, configuration, repository hygiene) and writes graded findings (`CR-n`) with file and line, and a verdict, in `06-review/code-review.md`. It never changes the code. You can reopen the implementation with the findings you pick; the fixed version makes the review outdated, so it runs again.

## Phase 7: Verify

The verifier sets up a fresh environment, runs the suite, and checks every acceptance criterion, business rule and NFR, reading the tests to make sure they really prove the criterion and writing extra checks in `07-verify/checks/` where needed. Each ends Pass, Fail or Not verified with its evidence; defects are recorded as `VD-n`. The verdict (Verified, Verified with exceptions, Not verified) is in `07-verify/verification-report.md`. A failed verification can reopen the implementation.

## Phase 8: Pull request

The PR author writes the story's single pull request in `08-pull-request/pull-request.md`: title, summary, what changed, how it was verified, a table of all eight phases with versions, approvers and verdicts, open items and a reviewer guide. When you choose "Approve, commit and open the pull request", the gate commits it, sends the story branch to GitHub (the remote guard checks first that phases 1-4, 6 and 7 are approved and committed) and opens the pull request into `main` with exactly that text, using the GitHub CLI if it's installed or giving you a link to open it. Nothing merges it but you.

## Tests

```
python -m unittest discover tests
```
