---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: pull-request
status: Approved               # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
  - "04-implementation-plan/implementation-plan.md v1.0"
  - "05-implementation/implementation.md v1.1"
  - "06-review/code-review.md v1.1"
  - "07-verify/verification-report.md v1.0"
pr_title: "SHOP-151: Add a delivery note to an order"
head: "sdlc/SHOP-151"
base: "main"
prepared_by: Pull request agent (/pull-request skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09        # YYYY-MM-DD
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 2
    used_for: "python scripts/tool_usage.py, grep -n"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "pr-author"
  - by: pr-author
    tool: Bash
    calls: 9
    used_for: "git branch, sed -n, grep -n, git diff"
  - by: pr-author
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/08-pull-request/pull-request.md"
  - by: orchestrator
    tool: Grep
    calls: 1
    used_for: "pr-body"
  - by: orchestrator
    tool: Read
    calls: 1
    used_for: "docs/sdlc/SHOP-151/08-pull-request/pull-request.md"
---

# Pull request: SHOP-151 — Add a delivery note to an order

The text between the markers below is the pull request description, exactly as it
will appear on GitHub.

<!-- pr-body -->
## Summary

- Customers can add an optional plain-text delivery note (at most 250 characters, one line, any language) when placing an order, and change or clear it until the order is out for delivery.
- The note appears on the driver's delivery sheet (all orders out for delivery) and, read-only with its last-changed time, on a support order view.
- Only the order's owner can change the note; markup in a note is always shown as literal text, and note text is never written to logs.
- This is the first code in `shop/`: a standard-library-only local app with minimal stand-ins for orders, sign-in and dispatch. The stand-ins are not for deployment.

## What changed

- **`shop/` (new package, 23 files, standard library only)**: note validator `notes.py` (BR-1 to BR-5, BR-9), order model `models.py`, SQLite store `store.py` with one conditional `UPDATE` for owner and status checks (DD-5), order service `service.py`, stand-in cookie identity `identity.py`, escaping HTML views `views.py`, WSGI app `web.py` (routes, Origin/Referer check, security headers including a no-script CSP, metadata-only logging) and `python -m shop` in `__main__.py`. `shop/README.md` explains how to run and test it.
- **Tests**: 109 tests in `shop/tests/`, including one test per acceptance criterion (`test_acceptance.py`), NFR tests (`test_nfr.py`) and at least one unit test for each business rule.
- **Pipeline documents** in `docs/sdlc/SHOP-151/`: the seven approved phase documents, the verification's end-to-end HTTP check script and its output (`07-verify/checks/`), and the tool-usage reports (`reports/`).
- 41 files, 6,468 lines added, nothing deleted. Commits: one per phase approval (9, including implementation and code review v1.1) plus one merge of `main`, which changes no story file.

## How it was verified

- Tests: `python -m unittest discover -s shop/tests -t .`: 109 passed, 0 failed, 0 skipped (also passed in a fresh virtual environment). The pipeline's own `python -m unittest discover tests`: 62 passed.
- `python scripts/trace_check.py SHOP-151 --tests shop/`: all checks OK.
- End to end: `docs/sdlc/SHOP-151/07-verify/checks/e2e_http_check.py` started the real server and drove it over HTTP with a browser-like client: 49 passed, 0 failed.
- Acceptance criteria: 12 pass, 0 fail, 0 not verified. All 9 business rules and all 7 NFRs pass (note save median 14.9 ms over HTTP; 500-order sheet median 67.2 ms). No defects.
- Verification verdict: **Verified**, at commit `3fd8c31`; later commits change nothing in `shop/`. Not checked in a real browser (see Open items).

## Pipeline record

All phases approved by Vivek Sharma on 2026-12-09.

| # | Phase | Document | Version | Approved | Verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | Requirements | `docs/sdlc/SHOP-151/01-requirements/requirements.md` | 1.0 | Vivek Sharma, 2026-12-09 | |
| 2 | Architecture | `…/02-architecture/architecture.md` | 1.0 | Vivek Sharma, 2026-12-09 | |
| 3 | Design review | `…/03-design-review/design-review.md` | 1.0 | Vivek Sharma, 2026-12-09 | Ready |
| 4 | Implementation plan | `…/04-implementation-plan/implementation-plan.md` | 1.0 | Vivek Sharma, 2026-12-09 | |
| 5 | Implementation | `…/05-implementation/implementation.md` | 1.1 | Vivek Sharma, 2026-12-09 | |
| 6 | Code review | `…/06-review/code-review.md` | 1.1 | Vivek Sharma, 2026-12-09 | Ready with minor changes |
| 7 | Verify | `…/07-verify/verification-report.md` | 1.0 | Vivek Sharma, 2026-12-09 | Verified |
| 8 | Pull request | this pull request | | | |

Implementation was reopened once (v1.1) to fix code review Blocker CR-1: with `Referrer-Policy: no-referrer`, browsers send `Origin: null` on form posts and the Origin check rejected every form. The code now sends `same-origin`; the review re-ran on v1.1 and confirmed the fix.

## Open items

Open code review findings (left open by the user's choice; none breaks a requirement):

- **CR-2 (Minor, security)**: the `Host` header is not checked, so DNS rebinding can get round the localhost-only binding and reach the support view, delivery sheet, sign-in and dispatch (`shop/web.py`).
- CR-3 (Note): POST bodies are parsed as form data whatever their `Content-Type`.
- CR-4 (Note): U+2028 and U+2029 line and paragraph separators are accepted in a note (BR-4 covers Cc only).
- CR-5 (Note): `PRAGMA user_version = 1` is a literal set on every open, so a future version-2 database would be stamped back to 1 (`shop/store.py`).
- CR-6 (Note): test helpers are duplicated in `test_acceptance.py`, `test_nfr.py` and `test_web.py`.
- CR-7 (Note): `--host 0.0.0.0` is accepted with no warning (`shop/__main__.py`).

Accepted risks and assumptions (architecture):

- R-1: the stand-ins have no real authentication and no CSRF token; anyone who can reach the app can sign in as any customer, change statuses and read notes. Bound to `127.0.0.1`; not for deployment.
- R-3: the repository's documented test command `python -m unittest discover tests` does not run `shop/tests`; use the command above.
- R-4: Unicode format characters (Cf, such as right-to-left override) are accepted in notes.
- A-8: leading and trailing whitespace, including line breaks and tabs, is trimmed before the control-character check, so only control characters inside the note are rejected.

Implementation deviations (recorded in implementation v1.1):

- D-1: an unreachable race after a 0-row conditional update answers 500 instead of a typed error (untested).
- D-2: the "`;` in the customer cookie" case is tested on the validator and sign-in, not as a cookie header.
- D-3: form percent-escapes are decoded strictly, so invalid UTF-8 gets 400.
- D-4: the NFR-4 test seeds its 500 orders through the store's private connection.
- D-5: `Referrer-Policy: same-origin` instead of `no-referrer` (the CR-1 fix). **Architecture v1.0 (section 9, DD-6) still says `no-referrer`**; the user chose a code-only fix, so the document and the code differ.

Not verified:

- **No real-browser check.** The browser smoke test (architecture section 14), including real-browser confirmation of the CR-1 fix, was done with a scripted client that sends what the standards say a browser sends, not with a browser. Steps to run it by hand are in `07-verify/verification-report.md` section 9; a 403 "Cross-site request rejected." on the app's own forms would be a CR-1 regression.

Open questions: none.

## Reviewer guide

- Start with `shop/README.md`, then `docs/sdlc/SHOP-151/07-verify/verification-report.md` sections 1 and 8–9 for the verdict and what is open.
- Closest look:
  - `shop/web.py`: the Origin/Referer check, `SECURITY_HEADERS` (the `same-origin` policy and why it must not be `no-referrer`), and request handling where CR-2 and CR-3 apply.
  - `shop/store.py` and `shop/service.py`: the conditional note `UPDATE` and the 404 → 403 → 409 → 400 error order.
  - `shop/views.py`: every dynamic value goes through the one escaping helper.
  - `shop/notes.py`: the validation order (trim, length, control characters).
- Tests that pin the behaviour: `shop/tests/test_acceptance.py` (AC-1 to AC-12) and `shop/tests/test_web.py` (`test_dr4_null_origin_rejected`, `test_cr1_referrer_policy_keeps_same_origin_posts_working`).
- Decide whether CR-2 should be fixed before merge, and whether to try the browser smoke test.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
<!-- /pr-body -->

## Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Pull request text | Pull request agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
