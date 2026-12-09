# capstone_claude
SDLC agentic pipeline: takes a user story from requirements to a pull request with Claude Code, keeping a human in the loop for every approval. See [CLAUDE.md](CLAUDE.md) for the architecture, phases and conventions.

## Running the pipeline

In Claude Code, from the repository root:

```
/sdlc samples/SHOP-142-saved-cards.docx     # start a new story
/sdlc SHOP-142                              # continue a story
/sdlc status SHOP-142                       # where is it?
```

The `/sdlc` orchestrator runs one phase at a time. For each phase it starts that phase's agent, relays the agent's questions to you, and holds the approval gate. Only after you pick "Approve and commit" does it commit the phase folder on branch `sdlc/<STORY-ID>`, and it asks before starting the next phase. The branch collects every phase of the story and nothing is pushed in between: a hook blocks pushes and pull requests until phase 8, which opens one pull request for the whole story.

| # | Phase | Agent | Status |
| --- | --- | --- | --- |
| 1 | Requirements | `requirements-analyst` | Implemented |
| 2 | Architecture | `architect` | Implemented |
| 3 | Design review | `design-reviewer` | Planned |
| 4 | Implementation planning | `planner` | Planned |
| 5 | Implementation | `implementer` | Planned |
| 6 | Review | `code-reviewer` | Planned |
| 7 | Verify | `verifier` | Planned |
| 8 | Pull request | `pr-author` | Planned |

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

## Tests

```
python -m unittest discover tests
```
