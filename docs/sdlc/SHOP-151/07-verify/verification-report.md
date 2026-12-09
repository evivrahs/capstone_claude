---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: verify
status: Approved               # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
  - "04-implementation-plan/implementation-plan.md v1.0"
  - "05-implementation/implementation.md v1.1"
  - "06-review/code-review.md v1.1"
verified_commit: "3fd8c31"
verdict: "Verified"
ac_pass: 12
ac_fail: 0
ac_not_verified: 0
defects: 0
prepared_by: Verification agent (/verify skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09        # YYYY-MM-DD
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 2
    used_for: "python scripts/tool_usage.py, timeout 300"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "verifier"
  - by: verifier
    tool: Bash
    calls: 21
    used_for: "git rev-parse, git status, cat docs/sdlc/SHOP-151/04-implementation-plan/implementation-plan.md, grep -n, sed -n (+9 more)"
  - by: verifier
    tool: Write
    calls: 2
    used_for: "docs/sdlc/SHOP-151/07-verify/checks/e2e_http_check.py, docs/sdlc/SHOP-151/07-verify/verification-report.md"
  - by: verifier
    tool: Edit
    calls: 4
    used_for: "docs/sdlc/SHOP-151/07-verify/checks/e2e_http_check.py"
---

# Verification report: SHOP-151 — Add a delivery note to an order

## 1. Verdict

**Verified.** All 12 acceptance criteria, all 9 business rules and all 7 NFRs pass.
Each AC has a passing automated test that sets up its *Given*, performs its *When*
and asserts its *Then*. Each AC was also confirmed end to end: the real server
(`python -m shop`) was driven over HTTP by a browser-like client. No defects were
found. One gap remains, and it does not count against any criterion: a **real
browser** was not available, so the browser smoke test in architecture section 14
(including the real-browser confirmation of the CR-1 fix) was done with a scripted
client that sends what the Fetch standard says a browser sends, not with a browser
(section 9). The open code review findings the user accepted (CR-2 Minor, CR-3 to
CR-7 Notes) are recorded in section 8. They are not graded as defects.

| ACs pass | ACs fail | ACs not verified | Defects |
| --- | --- | --- | --- |
| 12 | 0 | 0 | 0 |

## 2. Environment

| Item | Value |
| --- | --- |
| Commit | `3fd8c31` on `sdlc/SHOP-151` (last code change `1b905c8`). The working tree was clean, and `git status --short -- shop/` printed nothing. |
| OS, language | Windows 11 Home 10.0.26300, Python 3.10.6 |
| Set-up | No install step: standard library only, no `requirements.txt` (plan section 2). The suite was run with the system interpreter, then again in a **fresh virtual environment** (`python -m venv`, only pip and setuptools present) to show that no dependency is missing. |
| App under test | `python -m shop --host 127.0.0.1 --port <free port> --db %TEMP%\shop151-verify-*\shop.sqlite3`, started and stopped by `07-verify/checks/e2e_http_check.py`. The temporary folder was deleted afterwards. |
| Test doubles and credentials | Unit/integration suite: temporary SQLite under `%TEMP%`, `FakeClock`, in-process WSGI calls (plan section 2). End-to-end: none (real server, real sockets, real clock). No credentials exist or were needed. All data was made up. |

## 3. Test runs

| Run | Command | Result |
| --- | --- | --- |
| Full suite (system Python) | `python -m unittest discover -s shop/tests -t .` | 109 passed / 0 failed / 0 skipped (`Ran 109 tests in 6.001s`, `OK`) |
| Full suite (fresh venv) | `<venv>\Scripts\python.exe -m unittest discover -s shop/tests -t .` | 109 passed / 0 failed / 0 skipped (`Ran 109 tests in 2.379s`, `OK`) |
| Pipeline's own suite (R-3: both must pass) | `python -m unittest discover tests` | 62 passed / 0 failed / 0 skipped (`OK`) |
| AC test coverage | `python scripts/trace_check.py SHOP-151 --tests shop/` | All checks OK, exit 0 |
| End-to-end over HTTP | `python docs/sdlc/SHOP-151/07-verify/checks/e2e_http_check.py` | 49 passed / 0 failed, exit 0. Output in `07-verify/checks/e2e_http_check.out.txt` |

The suite has 109 tests. Implementation v1.0 had 107, and v1.1 added the two CR-1 tests.

```
Failing tests: none.  Skipped tests: none.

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

**What the end-to-end check does.** The script starts the server, then acts like a
browser. It keeps a cookie jar. It reads each form from the rendered HTML and submits
that form's own fields: named inputs, the selected `<option>`, and no unnamed buttons.
Every POST carries the same-origin `Origin` and the page's `Referer`, which is what
a browser sends under `Referrer-Policy: same-origin`. It follows every 303 with a GET
(Post/Redirect/Get) and records the status chain. It signs in as `cust-a` and
`cust-b`. It places orders with and without notes. It changes, trims, rejects and
clears a note, dispatches orders with the `/dispatch` form, then confirms the note is
read-only and that the delivery sheet and support view show it escaped. It also times
note saves and a 500-order sheet over HTTP, takes a `netstat` snapshot of the server
process's sockets, stops the server, and searches the server's log for note and
address text.

## 4. Acceptance criteria

The `test_acceptance.py` tests were read in full. Each one drives the WSGI app
through the same routes a browser uses and reads stored state back through the
service. The "E2E" checks are lines in `checks/e2e_http_check.out.txt`.

| AC | Criterion (short) | Result | Evidence |
| --- | --- | --- | --- |
| AC-1 | Place with note: Placed, owner, note, time = placement time | Pass | `test_acceptance.py::test_ac1_place_with_note` asserts status, `customer_id`, address, note and `delivery_note_updated_at == created_at == START_TIME`. `test_service.py::test_br8_placement_with_note_sets_time_equal_created_at`. E2E: "AC-1: place with note -> 303 -> order page 200", customer view and support view show Placed, address, note and a UTC time. |
| AC-2 | Place with no / empty / spaces note: no note, no time | Pass | `test_ac2_place_without_note` (subTests: no field, `""`, `"   "`), `test_br1_br8_placement_without_note_has_no_time`. E2E: empty and spaces show "No note" and no time on the support view. |
| AC-3 | 250 accepted unchanged; 251 rejected with limit and length, nothing saved, no order at placement | Pass | `test_ac3_length_limit`: a 250-code-point note with CJK and emoji at placement and on update; 251 gives 400 with "at most 250 characters (you entered 251)", the order count is unchanged, and the stored order is unchanged on update. `test_notes.py::test_br3_250_accepted`, `test_br3_251_rejected`. E2E: 400 at placement with the order count 3→3, the 250-character CJK/emoji note accepted unchanged, and 251 on update gives 400 with the note unchanged. |
| AC-4 | "  Leave with number 12  " stored trimmed | Pass | `test_ac4_whitespace_trimmed`, `test_br2_trims_leading_trailing`. E2E: the padded value submitted through the Save form is stored as "Leave with number 12". |
| AC-5 | Line break or tab rejected, note still "Side gate" | Pass | `test_ac5_control_chars_rejected` (`\n`, `\t`, `\r\n`): 400 with the single-line message, stored note unchanged. E2E: a tab typed into the field gives 400, and a crafted line break gives 400; the note is unchanged both times. |
| AC-6 | View, change (time updated), clear (time updated again) | Pass | `test_ac6_view_change_clear`: GET shows the note; the change is stored and the time advances; clear posts the rendered Clear form's fields (DR-2), the note is `None` and the time advances again. E2E: the page has Save and Clear forms; change 17:53:10 → 17:53:11; Clear form → "No note", 17:53:11 → 17:53:13. |
| AC-7 | After Out for delivery / Delivered / Cancelled: change or clear rejected, note and time unchanged | Pass | `test_ac7_locked_after_out_for_delivery` (subTests for all three statuses, set via `/dispatch`): change, clear and an invalid 251-character note each give 409 with "can no longer be changed because the order is <status>". Note and time are unchanged, and the page has no form. `test_service.py::test_br6_locked_for_each_non_placed_status`. E2E (Out for delivery): no note form; change, clear and invalid 251 each give 409 with the status; the support view is byte-identical before and after. |
| AC-8 | Customer B can't change A's note; nothing changes | Pass | `test_ac8_only_owner`: valid, empty and 251-character posts by `cust-b` each give 403, with no note, address or status in the body. The stored order is unchanged, and GET by `cust-b` gives 403 without the note. E2E: the same for GET and POST from a second signed-in browser. |
| AC-9 | Sheet lists Out for delivery orders with ID, address, note or "No note"; not Placed ones; empty message | Pass | `test_ac9_delivery_sheet` asserts the exact rows for orders 1 and 2, that "Ring twice" and order 3 are absent, and the empty message before and after. E2E: the empty message before dispatch; then rows `<td>id</td><td>address</td><td>note</td>`, "No note" for the order without one, and the Placed "Ring twice" order absent. |
| AC-10 | Support view shows ID, status, address, note, time; no way to change it | Pass | `test_ac10_support_view_read_only`: each `<dd>` including `2026-12-01 10:00:00 UTC`, no `method="post"`, no `/note`, no POST form. `test_views.py::test_br7_support_and_sheet_have_no_post_form`. E2E: the support view shows every field (also after dispatch: "Out for delivery"), with no POST form and no `/note` link. |
| AC-11 | `<script>alert(1)</script> & "gate"` stored exactly; shown as literal text on sheet, support and customer view | Pass | `test_ac11_markup_shown_as_text`: stored identically; all three views contain `&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;gate&quot;` and no `<script`; CSP present. `test_nfr.py::test_nfr1_inputs_literal_on_all_views`. E2E: the same on the customer view, the support view and the delivery sheet, over HTTP, with CSP `default-src 'none'` (no `script-src`, so inline script is blocked). "No script runs" rests on this evidence: the note reaches the page with no raw `<`, so an HTML parser cannot build an element from it, and the CSP forbids scripts anyway. It was not watched in a real browser (section 9). |
| AC-12 | "門の横 🚪 Côté jardin" accepted and shown unchanged on every view | Pass | `test_ac12_any_language`, `test_nfr5_round_trip_identical_in_all_views` (also checks `charset=utf-8`). E2E: unchanged on the customer view, the support view and the delivery sheet. |

### Error cases (requirements section 8)

| Situation | Result | Evidence |
| --- | --- | --- |
| Note > 250 after trimming | Pass | AC-3 rows above (400, message with limit and length, nothing saved, no order). |
| Control character | Pass | AC-5 rows above. |
| Change when Out for delivery / Delivered / Cancelled | Pass | AC-7 rows above (409, message names the status, note and time unchanged). |
| Change by a non-owner | Pass | AC-8 rows above (403, body has no note). |
| Order ID that doesn't exist | Pass | `test_nfr3_...` (404) and `test_service.py::test_dr1_precedence`. E2E: POST note to `/orders/999999/note` gives 404 "Order not found." |
| No orders out for delivery | Pass | AC-9 rows above ("No orders out for delivery."). |

## 5. Business rules

| BR | Rule (short) | Result | Evidence |
| --- | --- | --- | --- |
| BR-1 | Empty, missing or whitespace note = no note | Pass | `test_notes.py::test_br1_none_empty_whitespace_is_no_note`, `test_service.py::test_br1_br8_placement_without_note_has_no_time`, `test_ac2`, E2E AC-2. |
| BR-2 | Trim leading/trailing whitespace before checking | Pass | `test_br2_trims_leading_trailing`, `test_br2_trailing_newline_trimmed` (A-8: a trailing line break is trimmed, not rejected), `test_br2_br4_update_trims_then_validates`, `test_ac4`, E2E AC-4. |
| BR-3 | ≤ 250 code points after trim; 251 rejected, never truncated | Pass | `test_br3_250_accepted`, `test_br3_251_rejected`, `test_br3_length_counted_after_trim`, `test_br3_checked_before_br4`, `test_ac3` (CJK/emoji, so code points not bytes), E2E AC-3. `shop/notes.py:30` uses `len()` on the trimmed `str`. |
| BR-4 | No Cc control characters | Pass | `test_br4_internal_newline_rejected`, `test_br4_internal_tab_rejected`, `test_br4_other_cc_rejected`, `test_ac5`, E2E AC-5. `shop/notes.py:31` checks `unicodedata.category(ch) == "Cc"`. Cf characters (R-4) and U+2028/U+2029 (CR-4) are accepted, which matches the rule as written. |
| BR-5 | `< > & "` allowed, stored as entered, escaped on output | Pass | `test_br5_markup_and_quotes_kept_verbatim`, `test_views.py::test_nfr1_br5_every_page_escapes_note`, `test_nfr1_prefilled_value_attribute_escaped`, `test_ac11`, E2E AC-11. |
| BR-6 | Editable only while Placed | Pass | `test_br6_locked_for_each_non_placed_status`, `test_views.py::test_br6_non_placed_page_has_no_form`, `test_ac7`, `test_service.py::test_conditional_update_race`, E2E AC-7. |
| BR-7 | Only the owner changes the note; support and driver read-only | Pass | `test_br7_non_owner_rejected`, `test_br7_support_and_sheet_have_no_post_form`, `test_ac8`, `test_ac10`, E2E AC-8 and AC-10. Ownership is checked against the stand-in identity (A1); anyone can sign in as any customer (R-1, accepted). |
| BR-8 | Time set on every successful save incl. placement and clear; rejected saves don't change it; no note at placement = no time | Pass | `test_br8_placement_with_note_sets_time_equal_created_at`, `test_br8_change_and_clear_update_time`, `test_br8_add_note_to_order_placed_without_one`, `test_br8_rejected_save_keeps_time`, `test_br8_resave_same_text_updates_time`, `test_ac1`, `test_ac2`, `test_ac6`, `test_ac7`. E2E: the time advances on change and clear and is unchanged after the 409s. |
| BR-9 | Any language or script stored and shown unchanged | Pass | `test_br9_any_script_unchanged`, `test_views.py::test_br9_utf8_meta_and_text_unchanged`, `test_ac12`, `test_nfr5_...`, E2E AC-12 and the 250-character CJK/emoji note. |

## 6. Non-functional requirements

| NFR | Target | Result | Evidence |
| --- | --- | --- | --- |
| NFR-1 | 4 inputs appear as literal text on sheet, support and customer view | Pass | `test_nfr.py::test_nfr1_inputs_literal_on_all_views`: all 4 inputs × 3 views contain the escaped form and none of `<script`, `<b>`, `<img`, with CSP `default-src 'none'`. `test_views.py` escaping tests cover the attribute value, the address and the customer ID too. E2E AC-11 over HTTP. Not observed in a real browser (section 9). |
| NFR-2 | 0 outbound network calls | Pass | `test_nfr2_full_flow_makes_no_outbound_connection` (socket `connect`, `connect_ex` and `create_connection` patched to fail and never called), `test_nfr2_no_network_client_imports`. E2E: after the full run, `netstat -ano -p TCP` showed the server process holding only its LISTENING socket on 127.0.0.1, with no connection to a non-loopback address. That is a snapshot, not continuous monitoring. |
| NFR-3 | 0 occurrences of note text in logs | Pass | `test_nfr3_no_note_or_address_text_in_logs` (full flow, every rejection type and a 500, at DEBUG). E2E: the real server's stderr log (1,134 lines: one metadata line per request, about 1,130 requests, plus start-up lines) has none of the notes or addresses used, and has no `wsgiref` access lines (DR-5). |
| NFR-4 | Note save < 200 ms; 500-order sheet < 1 s | Pass | `test_nfr4_note_save_and_500_order_sheet` (in process, best of 5). E2E over real HTTP, all runs (not best-of): note save, 30 runs, median 14.9 ms, p95 37.9 ms, max 43.0 ms; delivery sheet with 500 rows, 10 runs, median 67.2 ms, p95/max 81.5 ms. |
| NFR-5 | `Côté jardin`, `門の横`, `🚪 side door` round-trip identically | Pass | `test_nfr5_round_trip_identical_in_all_views` (stored and shown identically, `text/html; charset=utf-8`). E2E AC-12. |
| NFR-6 | Each BR-1 to BR-9 has an automated unit test incl. 250/251 | Pass | Section 5: every BR has at least one `test_br<n>_` test, including `test_br3_250_accepted` and `test_br3_251_rejected`. `trace_check` OK. They run with the plan's test command. The repository's root command `python -m unittest discover tests` does not include them (R-3, accepted). |
| NFR-7 | Messages name the rule and, for length, the limit and the length entered | Pass | `shop/notes.py:15-19` and `shop/errors.py`: "The delivery note can be at most 250 characters (you entered N)."; "...must be a single line of text without line breaks, tabs or other control characters."; "...can no longer be changed because the order is <status>."; "You are not allowed to view or change this order."; "Order not found." Each is asserted in `test_ac3`, `test_ac5` and `test_ac7` and seen in E2E responses. |

## 7. Defects

None. No check failed, and no behaviour was found that contradicts the approved
requirements.

| ID | Severity | Breaks | Steps to reproduce | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — | — |

## 8. Open code review findings

There are no open Blocker or Major findings. CR-1 (Blocker) is resolved in
implementation v1.1. Verification confirmed that the app sends
`Referrer-Policy: same-origin` and that same-origin POSTs work end to end over HTTP,
while foreign and `null` Origins get 403 (E2E "DR-4" checks).

The user accepted the items below and left them open. They are recorded here and do
not affect the verdict:

| Item | Kind | What verification saw |
| --- | --- | --- |
| CR-2 | Minor (code review) | No `Host` check (DNS rebinding gets round the localhost binding). Not re-tested; the code is unchanged since the review re-probed it at `1b905c8`. |
| CR-3 to CR-7 | Notes (code review) | Not re-tested (Content-Type not enforced, U+2028/U+2029 accepted, `user_version` literal, duplicated test helpers, no warning for a non-loopback `--host`). None of them breaks a requirement. |
| R-1 | Architecture risk | The stand-in identity has no real authentication and no CSRF token. Confirmed in E2E: any customer ID can sign in. |
| R-3 | Architecture risk | The root test command doesn't run `shop/tests`. Both commands were run (section 3). |
| R-4 | Architecture risk | Cf format characters are accepted (BR-4 is Cc only). |
| A-8 | Architecture assumption | A trailing line break or tab is trimmed (BR-2) before BR-4, so it is accepted. Covered by `test_br2_trailing_newline_trimmed`. |
| D-1 to D-5 | Implementation deviations | D-1: a 500 on an unreachable race. D-2: the `;` cookie case is tested on the validator. D-3: strict percent-decoding. D-4: NFR-4 seeds through `store._conn`. D-5: `same-origin` instead of `no-referrer`. None changes a requirement's outcome. D-4's in-process seeding was cross-checked by the E2E timing, which built its 500 orders through HTTP. |

## 9. Not verified, and how to verify

No AC, BR or NFR is Not verified. One check outside the criteria could not be done
here:

- **Real-browser smoke test (architecture section 14; the CR-1 real-browser
  confirmation deferred to this phase).** No browser is available to the
  verification agent. The scripted client sends the same `Origin`, `Referer`,
  cookies and form fields that the Fetch and HTML standards require a browser to send
  under `Referrer-Policy: same-origin`, and every flow passed with it. What it cannot
  show is how a particular browser (for example Edge or Chrome) really behaves:
  whether it sends a real `Origin` rather than `null` on these form posts, whether
  it keeps the `SameSite=Lax` cookie, and that it renders the `<script>` note as text
  without running it. **How to verify:** run
  `python -m shop --db %TEMP%\shop-smoke.sqlite3` and open
  `http://127.0.0.1:8000/signin` in a browser. Sign in as `cust-a` and place an order
  with the note `<script>alert(1)</script> & "gate"`. Change the note, then clear it
  and set it again. Sign in as `cust-b` and open the order (expect 403). Use
  Dispatch to set the order to Out for delivery. Check that the note form is gone and
  that the delivery sheet and the support view show the note as text with no alert.
  Any 403 "Cross-site request rejected." on your own form would be a CR-1
  regression.

## 10. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Verification of `3fd8c31` | Verification agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
