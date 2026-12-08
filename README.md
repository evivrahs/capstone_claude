# capstone_claude
SDLC agentic pipeline: takes a user story from requirements to a pull request with Claude Code, keeping a human in the loop for every approval. See [CLAUDE.md](CLAUDE.md) for the phases and conventions.

## Phase 1: Requirements

In Claude Code, from the repository root:

```
/requirements samples/SHOP-142-saved-cards.docx
```

The agent:

1. Reads the story (`.docx`, `.md`, `.txt` or pasted text) with `scripts/read_story.py`.
2. Checks it for gaps (actors, scope, rules, data, errors, integrations, non-functional needs, acceptance criteria) and asks clarifying questions in up to three rounds. You can answer, let it decide (recorded as an assumption) or skip (recorded as an open question).
3. Writes `docs/sdlc/<STORY-ID>/requirements.md` with numbered FRs, NFRs and Given/When/Then acceptance criteria, plus a clarification log and traceability table.
4. Asks for approval. Only after "Approve and commit" does it commit that one file on branch `sdlc/<STORY-ID>`. It never pushes.

Jira and Confluence are not connected yet: export the issue or page to Word, or paste its text.

## Tests

```
python -m unittest discover tests
```
