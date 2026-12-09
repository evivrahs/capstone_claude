---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: implementation
status: Approved               # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
  - "04-implementation-plan/implementation-plan.md v1.0"
tasks_done: "13/13"
files_changed: 23
tests_passed: 107
tests_failed: 0
tests_skipped: 0
prepared_by: Implementation agent (/implement skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09        # YYYY-MM-DD
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 2
    used_for: "python scripts/tool_usage.py, git status"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "implementer"
  - by: implementer
    tool: Bash
    calls: 28
    used_for: "git status, cat docs/sdlc/SHOP-151/04-implementation-plan/implementation-plan.md, sed -n, awk /^## .*[Aa]cceptance/,/^## 1[0-9]|^## [7-9]\\. A/, grep -n (+8 more)"
  - by: implementer
    tool: Read
    calls: 2
    used_for: "bewgf1j7j.txt, bbyhwq7tx.txt"
  - by: implementer
    tool: Write
    calls: 15
    used_for: "shop/store.py, shop/tests/helpers.py, shop/tests/test_store.py, shop/service.py, shop/tests/test_service.py (+10 more)"
  - by: implementer
    tool: Edit
    calls: 4
    used_for: "shop/store.py, shop/service.py, shop/tests/test_service.py, shop/tests/test_views.py"
---

# Implementation: SHOP-151 — Add a delivery note to an order

## 1. Summary

The new package `shop/` was built with the standard library only (Python 3.10.6),
following the plan's 13 tasks in order. All 13 are done. The domain core is a pure
note validator (C-1), the order model and SQLite store with the conditional note
`UPDATE` (C-2, C-3), and an order service with the DR-1 error precedence (C-4). The
web side is the escaping HTML views (C-7), the stand-in cookie identity (C-5) and the
WSGI app with routes IF-1 to IF-7, an Origin/Referer check, security headers,
metadata-only logging and `python -m shop` (C-6). The suite
`python -m unittest discover -s shop/tests -t .` runs 107 tests: 107 pass, 0 fail and
0 are skipped. It passed three runs in a row. Every AC has at least one test that
names it, and each of BR-1 to BR-9 has a `test_br<n>_` unit test.

## 2. How to run

| Step | Command |
| --- | --- |
| Install | None. Standard library only; no `requirements.txt` and no virtual environment needed (plan section 2). |
| Run tests | `python -m unittest discover -s shop/tests -t .` (from the repository root). The pipeline's own tests still run with `python -m unittest discover tests`; both pass. |
| Run the app | `python -m shop [--host 127.0.0.1] [--port 8000] [--db PATH]`, then open `http://127.0.0.1:8000/signin` |
| Environment variables | `SHOP_DB_PATH` (optional): the database file. `--db` overrides it. The default is `shop/var/shop.sqlite3`, resolved from the package folder. No secrets. |

Manual smoke test for IT-10, run once by hand: `python -m shop --port 8765 --db
%TEMP%\shop-smoke.sqlite3`, then `GET /signin` and `GET /delivery-sheet`. Both
returned 200 `text/html; charset=utf-8`. Stderr showed only the `shop` logger's lines
(the database path, "serving on", and one metadata line per request). There was no
`wsgiref` access line (DR-5). The server was stopped and the temporary database
deleted. The browser smoke test in architecture section 14 is left to phase 7, as the
plan says.

## 3. Task log

| Task | Status | Files | Tests | Notes |
| --- | --- | --- | --- | --- |
| IT-1 | Done | `shop/__init__.py`, `shop/.gitignore`, `shop/models.py`, `shop/errors.py`, `shop/store.py`, `shop/tests/__init__.py`, `shop/tests/helpers.py` | `shop/tests/test_store.py` (8) | Times are written and read with the explicit `%Y-%m-%dT%H:%M:%S.%fZ` format (RK-1). `grep -n "execute(f\|% (" shop/store.py` finds nothing. The `PRAGMA user_version = 1` statement is a fixed literal, because PRAGMA takes no parameters. |
| IT-2 | Done | `shop/notes.py` | `shop/tests/test_notes.py` (12) | Checks run in the order trim, length, control characters (A-8). There is an extra test, `test_br3_checked_before_br4`, for that order. |
| IT-3 | Done | `shop/service.py` | `shop/tests/test_service.py` (placement and queries: 9) | Address check as in A-2. The address messages are new text, because A-2 gives the rule but no wording: "Please enter a delivery address.", "...at most 200 characters (you entered N).", and the single-line message. The service imports nothing from `shop.web` or `shop.views`. |
| IT-4 | Done | `shop/service.py` | `shop/tests/test_service.py` (update note: 9) | Precedence 404 → 403 → 409 → 400 (DR-1). The conditional `UPDATE` decides the save. After a 0-row result the order is re-read and the current error raised; see D-1 for the case that can't otherwise be reached. |
| IT-5 | Done | `shop/views.py` | `shop/tests/test_views.py` (12) | Save and Clear are two forms, each with exactly one named field, `note` (DR-2). There is no `maxlength` (DD-8). Sign-out is a POST form on the `/signin` page only, so the support and delivery-sheet pages have no POST form (AC-10). |
| IT-6 | Done | `shop/identity.py` | `shop/tests/test_identity.py` (6) | The cookie header is split by hand, and the first `shop_customer` pair decides. See D-2 for the `;` case. |
| IT-7 | Done | `shop/web.py`, `shop/tests/helpers.py` (`call`, `Result`, `FormParser`, `AppTestCase`) | `shop/tests/test_web.py` (sign-in and request handling: 14) | A path that matches a route but not its method gets 405 with `Allow` (the plan allowed 405 or 404). See D-3 for strict UTF-8 percent-decoding. |
| IT-8 | Done | `shop/web.py` | `shop/tests/test_web.py` (customer routes: 10) | All three DR-1 web variants and the DR-2 round-trip pass. A 409 re-shows the order page with the locked message and no form. A 400 re-shows the page built from `get_customer_order`. |
| IT-9 | Done | `shop/web.py` | `shop/tests/test_web.py` (read-only and dispatch: 5) | The support lookup `?order_id=` redirects with 303 to `/support/orders/{id}`. A value that isn't an ID gives 400, with the list re-shown and "Enter an order number.". POST to the support or sheet paths gives 405 or 404. |
| IT-10 | Done | `shop/__main__.py`, `shop/web.py` (`serve`, `QuietHandler`) | `shop/tests/test_main.py` (4) | `QuietHandler.log_message` does nothing. `log_request` and `log_error` both go through it, so neither is written (DR-5). The resolved database path is logged once. The manual smoke test is recorded in section 2. |
| IT-11 | Done | — | `shop/tests/test_acceptance.py` (12) | Exactly one `test_ac<n>_` method for each of AC-1 to AC-12. Status changes go through `/dispatch` (IF-7). |
| IT-12 | Done | — | `shop/tests/test_nfr.py` (6) | NFR-4 measured times on this machine, best of 5: note save 4.5 ms, 500-order sheet 16.0 ms (limits 200 ms and 1 s). The suite passed three runs in a row. See D-4. |
| IT-13 | Done | `shop/README.md` | — | Covers running the app, database path rules and OneDrive advice, both test commands, stand-ins and "not for deployment", and the Origin check without a CSRF token. |

## 4. Files changed

| File | Change | Task |
| --- | --- | --- |
| shop/.gitignore | Added | IT-1 |
| shop/__init__.py | Added | IT-1 |
| shop/models.py | Added | IT-1 |
| shop/errors.py | Added | IT-1 |
| shop/store.py | Added | IT-1 |
| shop/tests/__init__.py | Added | IT-1 |
| shop/tests/helpers.py | Added | IT-1, IT-7 |
| shop/tests/test_store.py | Added | IT-1 |
| shop/notes.py | Added | IT-2 |
| shop/tests/test_notes.py | Added | IT-2 |
| shop/service.py | Added | IT-3, IT-4 |
| shop/tests/test_service.py | Added | IT-3, IT-4 |
| shop/views.py | Added | IT-5 |
| shop/tests/test_views.py | Added | IT-5 |
| shop/identity.py | Added | IT-6 |
| shop/tests/test_identity.py | Added | IT-6 |
| shop/web.py | Added | IT-7, IT-8, IT-9, IT-10 |
| shop/tests/test_web.py | Added | IT-7, IT-8, IT-9 |
| shop/__main__.py | Added | IT-10 |
| shop/tests/test_main.py | Added | IT-10 |
| shop/tests/test_acceptance.py | Added | IT-11 |
| shop/tests/test_nfr.py | Added | IT-12 |
| shop/README.md | Added | IT-13 |

No file outside `shop/` and this phase folder was changed (`git status --short`
shows only `shop/` and `docs/sdlc/SHOP-151/05-implementation/`). The generated
`shop/__pycache__/` and `shop/tests/__pycache__/` are covered by the root
`.gitignore`. No database was created inside the repository: tests use
`%TEMP%`, and the smoke test used `%TEMP%\shop-smoke.sqlite3`.

## 5. Test results

Command: `python -m unittest discover -s shop/tests -t .` (from the repository root)

```
Ran 107 tests in 2.256s

OK
```

Passed 107, failed 0, skipped 0. Three later runs in a row: `Ran 107 tests in
2.398s OK`, `Ran 107 tests in 2.179s OK`, `Ran 107 tests in 2.311s OK`. The pipeline's
own suite, `python -m unittest discover tests`: `Ran 62 tests ... OK`.

Tests per file: `test_store.py` 8, `test_notes.py` 12, `test_service.py` 18,
`test_views.py` 12, `test_identity.py` 6, `test_web.py` 29, `test_main.py` 4,
`test_acceptance.py` 12, `test_nfr.py` 6.

### Acceptance criteria and their tests

Output of `python scripts/trace_check.py SHOP-151 --tests shop/`:

```
Traceability check for SHOP-151: FR 11, NFR 7, BR 9, AC 12, C 7, IF 8, DD 13, T 7
  test files found: 9
  OK  FRs/NFRs not in the traceability section: none
  OK  business rules the architecture never mentions: none
  OK  ACs without a planned test: none
  OK  requirement IDs cited but not defined in the requirements: none
  OK  C/IF/DD/T IDs cited but not defined in the architecture: none
  OK  components/interfaces not in the traceability section: none
  OK  ACs no test file names: none
```

| AC | Tests | Result |
| --- | --- | --- |
| AC-1 | `test_acceptance.py :: test_ac1_place_with_note`; `test_service.py :: test_br8_placement_with_note_sets_time_equal_created_at` | Pass |
| AC-2 | `test_acceptance.py :: test_ac2_place_without_note`; `test_service.py :: test_br1_br8_placement_without_note_has_no_time`; `test_notes.py :: test_br1_none_empty_whitespace_is_no_note` | Pass |
| AC-3 | `test_acceptance.py :: test_ac3_length_limit`; `test_notes.py :: test_br3_250_accepted`, `test_br3_251_rejected`; `test_service.py :: test_placement_invalid_note_creates_no_order` | Pass |
| AC-4 | `test_acceptance.py :: test_ac4_whitespace_trimmed`; `test_notes.py :: test_br2_trims_leading_trailing` | Pass |
| AC-5 | `test_acceptance.py :: test_ac5_control_chars_rejected`; `test_notes.py :: test_br4_internal_newline_rejected`, `test_br4_internal_tab_rejected`, `test_br4_other_cc_rejected` | Pass |
| AC-6 | `test_acceptance.py :: test_ac6_view_change_clear` (Clear posts the rendered form's fields); `test_service.py :: test_br8_change_and_clear_update_time`; `test_web.py :: test_dr2_clear_posts_rendered_form_fields` | Pass |
| AC-7 | `test_acceptance.py :: test_ac7_locked_after_out_for_delivery` (Out for delivery, Delivered, Cancelled; change, clear and a 251-character note); `test_service.py :: test_br6_locked_for_each_non_placed_status`; `test_web.py :: test_dr1_locked_invalid_note_409` | Pass |
| AC-8 | `test_acceptance.py :: test_ac8_only_owner` (valid, empty and 251-character notes, plus GET by `cust-b`); `test_service.py :: test_br7_non_owner_rejected`; `test_web.py :: test_dr1_non_owner_invalid_note_403_no_details` | Pass |
| AC-9 | `test_acceptance.py :: test_ac9_delivery_sheet` | Pass |
| AC-10 | `test_acceptance.py :: test_ac10_support_view_read_only` | Pass |
| AC-11 | `test_acceptance.py :: test_ac11_markup_shown_as_text`; `test_nfr.py :: test_nfr1_inputs_literal_on_all_views` | Pass |
| AC-12 | `test_acceptance.py :: test_ac12_any_language`; `test_nfr.py :: test_nfr5_round_trip_identical_in_all_views` | Pass |

Business rules (NFR-6): BR-1, BR-2, BR-3, BR-4, BR-5 and BR-9 in `test_notes.py`;
BR-6, BR-7 and BR-8 in `test_service.py`. Each has at least one test whose name starts
`test_br<n>_`, and BR-3 includes the 250/251 boundary. NFR tests: NFR-1 to NFR-5 in
`test_nfr.py`; NFR-2 (default host) and DR-5 also in `test_main.py`.

## 6. Deviations from the plan

| Task | Deviation | Reason |
| --- | --- | --- |
| IT-4 (D-1) | After a 0-row conditional `UPDATE`, if the re-read order is still found, owned and Placed, `update_note` raises `RuntimeError` (so the app answers 500) instead of a typed error. | The plan doesn't cover this case. It can only happen if the row changed and changed back between the two statements. Answering 500 is safer than reporting a save that didn't happen. It can't be reached in the single-threaded app, so it has no test. |
| IT-6 (D-2) | The DR-3 case "a cookie value containing `;`" is tested on the validator (`valid_customer_id("a;b")` is False) and on `POST /signin` (400, no cookie), not as a cookie header. | In a `Cookie` header, `;` separates pairs, so `shop_customer=a;b` is read as the value `a` followed by a separate pair `b`. A value containing `;` can't reach the app through the cookie. The test explains this. |
| IT-7 (D-3) | Form parsing decodes percent-escapes strictly (`parse_qsl(..., errors="strict")`), so a percent-encoded byte sequence that isn't UTF-8 (`note=%FF%FE`) also gets 400. | Browsers percent-encode form bodies, so checking only `body.decode("utf-8")` (the plan's step) would let invalid UTF-8 through as U+FFFD replacement characters, against BR-9 and the "not valid UTF-8 → 400" rule in architecture section 6. Both forms are tested. |
| IT-12 (D-4) | The NFR-4 test seeds its 500 orders with one `executemany` on the store's connection (`store._conn`), not through 500 `place_order` calls. The NFR-2 test also patches `socket.socket.connect_ex`. | Seeding: speed only (one transaction instead of 500); the measured operations still go through the service and the WSGI app. `connect_ex`: one more way to open a connection, so the check is stricter. `test_store.py` also uses `store._conn` for the CHECK-constraint and `user_version` tests. |

## 7. Review findings fixed

None. This is the first version.

## 8. Known issues and limitations

- The stand-ins have no real authentication and no CSRF token: anyone who can reach
  the app can sign in as any customer and change statuses (R-1, accepted). The
  Origin/Referer check (DR-4) stops cross-site browser posts but not scripts that
  send neither header. The server binds to `127.0.0.1` by default, and the README
  says "not for deployment".
- `python -m unittest discover tests`, the repository's documented command, doesn't
  run `shop/tests` (R-3, accepted). Both commands are in `shop/README.md`.
- The NFR-4 timings are wall-clock times on this machine (best of 5). The margin is
  large: about 5 ms against 200 ms, and about 16 ms against 1 s.
- Unicode format characters (category Cf, such as right-to-left override) are
  accepted in notes, because BR-4 covers Cc only (R-4, accepted).
- The browser smoke test (architecture section 14) is for phase 7.

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | First implementation: IT-1 to IT-13 | Implementation agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
