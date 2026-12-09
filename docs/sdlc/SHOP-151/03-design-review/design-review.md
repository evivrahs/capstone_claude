---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: design-review
status: Approved               # Draft | Approved
version: "1.0"
inputs:                        # the approved documents this review looked at
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
verdict: "Ready"
blockers: 0
majors: 0
minors: 3
notes: 4
prepared_by: Design review agent (/design-review skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09        # YYYY-MM-DD
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 1
    used_for: "python scripts/tool_usage.py"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "design-reviewer"
  - by: design-reviewer
    tool: Bash
    calls: 1
    used_for: "git status"
  - by: design-reviewer
    tool: Read
    calls: 2
    used_for: "docs/sdlc/SHOP-151/01-requirements/requirements.md, docs/sdlc/SHOP-151/02-architecture/architecture.md"
  - by: design-reviewer
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/03-design-review/design-review.md"
---

# Design review: SHOP-151 — Add a delivery note to an order

## 1. Verdict

**Ready.** The design is the right size for the story. It delivers every FR and
NFR as approved and traces cleanly. The rules sit in a pure validator and a
service whose single conditional `UPDATE` makes the owner and status checks
atomic. Escaping happens in one place and is backed by a no-script CSP. The
review found no Blocker or Major. The three Minors are gaps in how the design is
specified: which error wins when a rejected note is shown again (DR-1), how
"Clear note" fits the duplicate-field rule (DR-2), and tests for the stand-in
identity (DR-3). Each can be settled in the implementation plan without
reopening the architecture.

| Blocker | Major | Minor | Note |
| --- | --- | --- | --- |
| 0 | 0 | 3 | 4 |

## 2. Scope

- **Reviewed**: `02-architecture/architecture.md` v1.0, against
  `01-requirements/requirements.md` v1.0.
- **Also looked at**: the source story as quoted in requirements section 2;
  `CLAUDE.md` (development and test conventions); the design-review template. No
  `shop/` code exists yet, so there was no code to check against.
- **Not reviewed**: The decisions the user already accepted (A-8: line breaks at
  the ends of a note are trimmed; DD-10/R-3: the `shop/` test command; R-1: no real
  authentication; R-6: OneDrive locking the SQLite file) were reviewed only for new
  problems. None of them was re-graded.

## 3. Traceability check

Output of `python scripts/trace_check.py SHOP-151`, unchanged:

```
Traceability check for SHOP-151: FR 11, NFR 7, BR 9, AC 12, C 7, IF 8, DD 13, T 7
  OK  FRs/NFRs not in the traceability section: none
  OK  business rules the architecture never mentions: none
  OK  ACs without a planned test: none
  OK  requirement IDs cited but not defined in the requirements: none
  OK  C/IF/DD/T IDs cited but not defined in the architecture: none
  OK  components/interfaces not in the traceability section: none
```

There are no mechanical gaps. A manual check of the mappings (does the named
component really deliver the requirement?) found them all true. The one exception
is that C-5 (stand-in identity) has no planned test of its own; that is DR-3.

## 4. Findings

| ID | Severity | Area | Where | Finding | Recommendation |
| --- | --- | --- | --- | --- | --- |
| DR-1 | Minor | Security and privacy / Errors | IF-4 errors, section 7 "Change or clear the note", section 11 | Validation runs before any database access. A note that fails BR-3 or BR-4 therefore returns 400 with "order page re-shown with the entered value", even when the order doesn't exist, belongs to another customer or isn't Placed. The design doesn't say which error wins in those cases. It also doesn't say that re-showing the page must go through the owner check. Rendering the order page for a non-owner would show the address and status, against the FR-6 error row ("the response doesn't show the order's note") and BR-7. | Specify which error wins on IF-4: not found (404), then not owner (403), then not Placed (409), then validation (400). Either look up the order before validating, or re-show the page with `get_customer_order` so that 404 and 403 come first. Add an AC-8 variant in which `cust-b` posts an invalid note (for example 251 characters) to `cust-a`'s order and gets 403 with no order details. Add an AC-7 variant in which an invalid note on an Out for delivery order gets 409. |
| DR-2 | Minor | Internal consistency | IF-3 ("Save note" and "Clear note" buttons), IF-4 ("Clear note" submits an empty value), section 6 common rules ("a field sent more than once gets 400") | If "Clear note" is a submit button with `name="note" value=""` in the same form as the note `<input>`, the browser sends `note` twice. The common rule then returns 400, so the customer can't clear the note (FR-4, AC-6). | State how Clear is built: a separate small form posting a hidden `note=""`, or a different button field (for example `action=clear`) that the web layer turns into an empty note. Have the AC-6 web test post exactly what the rendered page's Clear control sends. |
| DR-3 | Minor | Testability | C-5, IF-1, section 9 "Cookie", T-5, T-6 | Section 9 says the cookie is checked against the A-1 format on every request and an invalid cookie counts as signed out. C-5 is the only gate for customer routes (BR-7), but no test is planned for it. The AC tests only use well-formed IDs. | Add C-5 unit tests to T-5: a missing cookie, an empty value, a value longer than 64 characters, characters outside A-1 (`;`, space, non-ASCII), and several cookies in one header. Each must count as signed out (303 to `/signin`), or for the multi-cookie header, resolve to the right ID. Also test that `POST /signin` with a bad ID returns 400 and sets no cookie. |
| DR-4 | Note | Security and privacy | R-1 mitigation, section 9 "Cookie", IF-7, IF-1 | Section 9 says `SameSite=Lax` "stops cross-site form posts from carrying the cookie". That only protects routes that need the cookie. `POST /dispatch/orders/{id}/status` and `POST /signin` need no cookie, so any web page open in the same browser can post to `127.0.0.1:8000`. Such a page could set an order to Out for delivery, which locks its note, or sign the browser in as another customer. `form-action 'self'` limits only forms on the shop's own pages. The user accepted this under R-1 (no CSRF token), and the impact is small because the server is local-only. | Optional and cheap: reject a POST whose `Origin` header (or `Referer` when `Origin` is missing) doesn't match the server's own host. If not done, change the R-1 wording so it doesn't suggest that SameSite covers the open routes. |
| DR-5 | Note | Operability / NFR-3 | Section 12, NFR-3 row in section 10, DD-1 | `wsgiref.simple_server.WSGIRequestHandler` writes its own access log line to stderr, with the full request line and query string. That bypasses the `shop` logger and the metadata-only policy in DD-11. The NFR-3 test calls the WSGI app in process, so it never runs this path. Today it's harmless because notes never go in URLs. | Override `log_message` and `log_request` in a small handler subclass so they go through the `shop` logger or are suppressed. That leaves one logging policy. |
| DR-6 | Note | Testability / NFR-4 | Section 10 NFR-4 row, T-6 | Assertions on wall-clock time in the regular unit-test run can fail on a busy machine. The project folder is also synced by OneDrive (R-6). | Keep the timing test, but make sure it uses a temporary database outside the synced folder. Measure several runs and take the best or the median, and give the failure message the measured time. |
| DR-7 | Note | Operability | DD-2, section 15 | The default database path `shop/var/shop.sqlite3` doesn't say what it is relative to (the working directory or the package). It also doesn't say whether `var/` is created when missing. `sqlite3.connect` fails if the folder doesn't exist. | Resolve the default path relative to the package directory and create `var/` on start. Document this in `shop/README.md`. |

## 5. Blocker and major findings in detail

None.

## 6. Strengths

- **An atomic rule check (DD-5)**: a single `UPDATE ... WHERE order_id=? AND
  customer_id=? AND status='placed'`. A second read only picks the error, so a
  status change between loading the page and saving can't let an edit through.
- **Escaping in one place, plus a second layer (DD-6, DD-7)**: the note is stored
  raw. It is escaped on output by one helper, only in element text or quoted
  attributes, and a CSP blocks every script. The AC-11 and NFR-1 tests check all
  three views.
- **Careful Unicode handling**: code points are counted with Python `len` and
  SQLite `length()`. DD-8 deliberately leaves out `maxlength`, because browsers
  count it in UTF-16 units. That catch protects BR-3 and NFR-5 for emoji.
- **Testable by design**: the pure validator, the injected and steppable clock
  (DD-9), and WSGI tests in process make AC-1 and AC-6 deterministic and need no
  sockets.
- **Upstream issues stated openly**: both requirement ambiguities (BR-2/BR-4 and
  the NFR-6 command) are recorded with their effect on the design and a way out
  that touches only one place.

## 7. Review checklist

| # | Area | Result |
| --- | --- | --- |
| 1 | Requirements fidelity | Pass. Every FR and NFR is delivered as approved. Additions (sign-in page, `/orders` list, `/dispatch`, `created_at`) are stand-ins or support that the requirements allow (Q4, A1). The A-8 trim-then-check reading was accepted by the user. |
| 2 | Traceability | Pass (section 3). The mappings were checked by hand. C-5's missing test is DR-3. |
| 3 | Internal consistency | Findings DR-2. Otherwise the names, status values, error types, HTTP codes and messages agree across sections 5, 6, 8, 11 and 13. |
| 4 | Security and privacy | Findings DR-1, DR-4 (Note). Ownership, escaping, parameterised SQL, cookie flags, no note text in URLs or logs, and binding to localhost are all covered. R-1 was accepted. |
| 5 | Non-functional requirements | Pass, with DR-5 and DR-6 as Notes. Each NFR has a mechanism and a measurable test. |
| 6 | Errors and resilience | Findings DR-1. Every row in the requirements' error table is handled (section 11). Idempotency and duplicate orders are addressed (R-5). |
| 7 | Data | Pass. CHECK constraints back up BR-3 and the status set. `user_version` is set for later migrations. There is no existing data. A single-threaded server avoids write contention (A-5). DR-7 (Note) covers the database path. |
| 8 | Testability | Findings DR-3, DR-6 (Note). Every AC has a concrete test that would prove it. The fixed clock and the temporary database are realistic. |
| 9 | Operability | Pass, with DR-5 and DR-7 as Notes. Logging is defined, rollout and rollback are trivial, and having no metrics fits a local stand-in. |
| 10 | Simplicity and fit | Pass. Standard library only, small modules and `unittest` match the repository. Nothing is over-built for the story. |
| 11 | Decisions, risks and open questions | Pass. The decisions are justified with alternatives. The accepted risks (R-1, R-3, R-6) and the workaround (A-8) are recorded. There are no open questions. DR-4 notes that R-1's mitigation text claims slightly more than it delivers. |
| 12 | Work outline | Pass. T-1 to T-7 cover every component and interface in an order that can be built step by step. Unit tests come with T-2 and T-3, web tests come after T-5, and DR-3 adds C-5 tests to T-5. |

## 8. Open questions

None.

## 9. Earlier findings

None. This is the first review.

## 10. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Review of architecture v1.0 | Design review agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
