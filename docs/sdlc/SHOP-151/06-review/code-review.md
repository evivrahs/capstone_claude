---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: review
status: Approved               # Draft | Approved
version: "1.1"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
  - "04-implementation-plan/implementation-plan.md v1.0"
  - "05-implementation/implementation.md v1.1"
reviewed_commit: "1b905c8"
verdict: "Ready with minor changes"
blockers: 0
majors: 0
minors: 1
notes: 5
prepared_by: Code review agent (/sdlc-review skill)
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
    used_for: "code-reviewer"
  - by: code-reviewer
    tool: Bash
    calls: 10
    used_for: "git rev-parse, cat docs/sdlc/SHOP-151/06-review/code-review.md, sed -n, ls -d, grep -n (+2 more)"
  - by: code-reviewer
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/06-review/code-review.md"
---

# Code review: SHOP-151 — Add a delivery note to an order

## 1. Verdict

**Ready with minor changes.** Implementation v1.1 fixes the Blocker CR-1 correctly
and does nothing else. Every response now sends `Referrer-Policy: same-origin`, so a
browser's same-origin form post keeps its real `Origin`. `Origin: null` is still
rejected, and the test helper now sends a browser-like `Origin` on every POST, so the
whole suite runs the browser path. All 109 tests pass, and the fix broke nothing
elsewhere in `shop/`. One Minor (CR-2, no `Host` check, so DNS rebinding gets round
the localhost-only binding) and five Notes (CR-3 to CR-7) stay open because the user
chose not to fix them in this round. Their grades are unchanged. There are no new
findings. Verification can go ahead; phase 7's browser smoke test is the first real
browser check of the CR-1 fix.

| Blocker | Major | Minor | Note |
| --- | --- | --- | --- |
| 0 | 0 | 1 | 5 |

## 2. Scope

- **Reviewed**: the change from implementation v1.0 to v1.1
  (`git diff bcc8933 1b905c8 -- shop/`: `shop/web.py`, `shop/tests/helpers.py`,
  `shop/tests/test_web.py`, `shop/README.md`), read in full, and the whole of `shop/`
  at commit `1b905c8` (`git diff main...1b905c8 -- shop/`, 23 files), checked again for
  anything the fix broke. Checked against requirements v1.0, architecture v1.0, design
  review v1.0, implementation plan v1.0 and implementation v1.1 (deviation D-5).
- **Accepted decisions** (graded only for new problems): R-1, R-3, R-4, A-8,
  deviations D-1 to D-4 as in v1.0, and now D-5 (`same-origin` instead of the
  architecture's `no-referrer`, a code-only fix chosen by the user). D-5 is justified:
  see section 7, row 2.
- **Not reviewed**: the browser smoke test (architecture section 14), which belongs
  to phase 7. Pipeline-tooling commits on the branch (they don't touch `shop/`).

## 3. Automated checks

| Check | Command | Result |
| --- | --- | --- |
| Tests (`shop/`) | `python -m unittest discover -s shop/tests -t .` | 109 passed, 0 failed, 0 skipped (`Ran 109 tests in 2.218s OK`, Python 3.10.6). Up from 107: the two new tests in `test_web.py`. |
| Tests (pipeline) | `python -m unittest discover tests` | 62 passed (`Ran 62 tests ... OK`) |
| AC test coverage | `python scripts/trace_check.py SHOP-151 --tests shop/` | All covered |
| Linter / type checker | None named in the plan | N/A |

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

Read-only probes run against the committed code (in process, temporary database, no
project files written):

| Probe | v1.0 result | v1.1 result |
| --- | --- | --- |
| `Referrer-Policy` on `GET /signin` | `no-referrer` | `same-origin` |
| `POST /signin` with `Origin: http://127.0.0.1:8000` (what a browser now sends) | 303 | 303 |
| `POST /signin` with `Origin: null` | 403 | 403 (still rejected, as it should be) |
| `GET /support/orders` with `Host: evil.example:8000` | 200 | 200 (CR-2 open) |
| `POST /signin` with `Host` and `Origin` both `evil.example:8000` (DNS rebinding) | 303 | 303 (CR-2 open) |
| `POST /signin` with `Content-Type: text/plain` | 303 | 303 (CR-3 open) |

How the fix was checked against the Fetch standard ("append a request `Origin`
header"): for a non-GET/HEAD request whose mode isn't `cors`, the policy
`same-origin` gives `null` only when the request's origin differs from its URL's
origin. The app's own form posts are same-origin, so they carry
`Origin: http://127.0.0.1:8000`. A cross-site form post is governed by the attacking
page's policy, not ours, and arrives with either that site's origin or `null`; both
are rejected. The `Referer` fallback branch is unchanged and is still tested with
`origin=None`.

## 4. Findings

Line numbers are at `1b905c8`; `shop/web.py` moved by 4 to 5 lines after line 40.

| ID | Severity | Area | Where | Finding | Fix |
| --- | --- | --- | --- | --- | --- |
| CR-1 | Blocker | Correctness / Security | `shop/web.py:40-44`, `shop/web.py:330-347` | **Resolved in v1.1.** `Referrer-Policy: same-origin`; `Origin: null` still rejected; `helpers.call` sends a same-origin `Origin` on POST by default; `test_dr4_null_origin_rejected` and `test_cr1_referrer_policy_keeps_same_origin_posts_working` added; recorded as D-5. Not counted in the totals. | None. |
| CR-2 | Minor | Security | `shop/web.py:146-164`, `shop/web.py:330-354` | **Open** (not fixed, user's choice). The `Host` header is never checked, and the Origin check compares against `Host` itself. A web page that uses DNS rebinding to point its own name at `127.0.0.1` passes the Origin check and can read `/support/orders/{id}` and `/delivery-sheet` (notes and addresses, personal data per NFR-3), sign in as any customer and change statuses. That gets round the localhost binding, which is R-1's main mitigation. Re-probed at `1b905c8`: unchanged. | In `ShopApp.__call__`, accept only a `Host` of `127.0.0.1:<port>`, `localhost:<port>` or the configured `--host`, and answer 400 otherwise, before routing. Pass the allowed hosts from `serve()`/`create_app`. Add a test with `Host: evil.example:8000` for one GET and one POST. |
| CR-3 | Note | Security | `shop/web.py:357-381` | **Open.** `read_form` parses every POST body as `application/x-www-form-urlencoded` whatever its `Content-Type`, so a `text/plain` or `multipart/form-data` body is accepted (or silently read as empty fields). With CR-1 fixed the CSRF impact is small. | Answer 415 when `CONTENT_TYPE` (without parameters) isn't `application/x-www-form-urlencoded`; one test. |
| CR-4 | Note | Correctness | `shop/notes.py:31` | **Open.** U+2028 LINE SEPARATOR and U+2029 PARAGRAPH SEPARATOR (categories Zl and Zp) inside a note are accepted. BR-4 names Cc only, so this meets the rule as written, but A6 says "a note is a single line". Like R-4 (Cf), this is a gap in the rule, not in the code. | No change now. If it matters, a later story can extend BR-4 to Zl and Zp (one line in C-1 plus a test). |
| CR-5 | Note | Data / Maintainability | `shop/store.py:82` | **Open.** `PRAGMA user_version = 1` is a literal next to the unused constant `SCHEMA_VERSION`, and it runs on every open. A later version-2 database opened by this code would be stamped back to 1. | Read `user_version` first and set it only when it is 0, using `SCHEMA_VERSION` (an `int`, so `f"PRAGMA user_version = {int(SCHEMA_VERSION)}"` is safe). |
| CR-6 | Note | Readability / Tests | `shop/tests/test_acceptance.py:29-51`, `shop/tests/test_nfr.py:27-48` | **Open.** `place_ok`, `save_note`, `dispatch` and `three_views` are copied into both test files (`test_web.py:22` has a third `dispatch`). | Move them into a mixin in `shop/tests/helpers.py`. |
| CR-7 | Note | Configuration and operations | `shop/__main__.py:41` | **Open.** `--host 0.0.0.0` is accepted silently, which exposes the open support, sheet and dispatch pages to the network with no sign-in. | Log a warning at start-up when the host isn't a loopback address. |

## 5. Blocker and major findings in detail

None open. CR-1 (Blocker in v1.0) is resolved; see section 8.

## 6. Strengths

- **The CR-1 fix is minimal and well placed**: one header value, with a comment at
  `SECURITY_HEADERS` (`shop/web.py:40-43`) that says why it must not go back to
  `no-referrer`. No exception was added for `Origin: null`, so sandboxed frames and
  `data:` pages are still refused.
- **The test gap that let CR-1 through is closed at the root**: `helpers.call` now
  sends `Origin: http://127.0.0.1:8000` on every POST by default
  (`shop/tests/helpers.py:85-112`), so all 109 tests exercise the browser path, and
  the "no header" path is kept explicit with `origin=None`
  (`test_dr4_no_origin_allowed`, `test_dr4_foreign_referer_rejected`). Explicit
  `HTTP_ORIGIN` values in `headers` still override the default, so the two
  foreign-origin tests (`test_web.py:139`, `test_nfr.py:137`) still test what they
  say.
- **The new null-origin test checks effects, not only status**: it covers dispatch,
  sign-in and note save, asserts no `Set-Cookie`, and checks that the stored status
  and note are unchanged (`shop/tests/test_web.py:164-177`).
- From v1.0, unchanged: atomic conditional `UPDATE` with a clear error order (DR-1),
  escaping in one helper with a no-script CSP, strict input handling, no personal
  data in logs (DR-5), one test per AC through the WSGI app, Python 3.10 pitfalls
  avoided.

## 7. Review checklist

| # | Area | Result |
| --- | --- | --- |
| 1 | Correctness | Pass, with CR-4 (Note). CR-1 resolved: same-origin form posts are accepted under the new policy (probe and `test_cr1_referrer_policy_keeps_same_origin_posts_working`). Every FR, AC and BR still behaves as in v1.0; all AC tests pass with the browser-like `Origin`. |
| 2 | Conformance to architecture and plan | Pass. D-5 is a justified deviation: architecture section 9 / DD-6 name `no-referrer`, which together with the DR-4 Origin check (IT-7) rejected every browser form post. `same-origin` keeps DD-6's intent (no `Referer` sent to other sites) and no note or address is ever in a URL, so NFR-3 holds. The architecture document still says `no-referrer`; the user chose a code-only fix (see upstream issue below). |
| 3 | Security | Findings CR-2 (Minor, open), CR-3 (Note, open). The fix adds no exposure: `same-origin` sends the `Referer` only to the app itself, and `Origin: null` and foreign origins are still refused. Ownership checks, escaping, parameterised SQL and cookie flags unchanged. |
| 4 | Errors and resilience | Pass. Unchanged since v1.0; the 403 message and no-cookie behaviour on rejection are now tested for `null`. |
| 5 | Data and concurrency | Pass, with CR-5 (Note, open). Unchanged since v1.0. |
| 6 | Tests | Pass, with CR-6 (Note, open). The helper's browser-like default closes the gap behind CR-1. One small redundancy, not graded: `test_cr1_...` passes `origin="http://127.0.0.1:8000"`, which is already the default, and its `assertNotEqual(..., "no-referrer")` is weaker than the exact `same-origin` check in `test_security_headers_on_every_response`; the pair still pins the behaviour. |
| 7 | Readability and maintainability | Pass, with CR-6 (Note, open). The new comment and docstrings are accurate and cite CR-1/DR-4. |
| 8 | Performance | Pass. Unchanged; the suite runs in about 2.2 s. |
| 9 | Configuration and operations | Pass, with CR-7 (Note, open). README Security section updated to match the new policy. |
| 10 | Repository hygiene | Pass. 23 tracked files under `shop/`, no `__pycache__` or database files tracked, no dependencies added. |

## 8. Earlier findings

From code review v1.0 (implementation v1.0 at `bcc8933`, verdict Not ready).

| ID | v1.0 severity | Status at `1b905c8` | Evidence |
| --- | --- | --- | --- |
| CR-1 | Blocker | **Resolved** | `shop/web.py:44` sends `same-origin`; `check_same_origin` still rejects `null`. `helpers.call` sends a browser-like `Origin` on POST. New tests `test_dr4_null_origin_rejected` and `test_cr1_referrer_policy_keeps_same_origin_posts_working` pass; `test_security_headers_on_every_response` expects `same-origin`. Recorded as deviation D-5 in implementation v1.1. Real-browser confirmation is left to phase 7's smoke test. |
| CR-2 | Minor | **Open** | Not fixed (user's choice). Re-probed: `Host: evil.example:8000` still gets 200 on GET and 303 on POST with a matching `Origin`. |
| CR-3 | Note | **Open** | Not fixed (user's choice). `text/plain` POST still gets 303. |
| CR-4 | Note | **Open** | Not fixed (user's choice). `shop/notes.py:31` unchanged. |
| CR-5 | Note | **Open** | Not fixed (user's choice). `shop/store.py:82` unchanged. |
| CR-6 | Note | **Open** | Not fixed (user's choice). Helpers still duplicated. |
| CR-7 | Note | **Open** | Not fixed (user's choice). `shop/__main__.py:41` unchanged. |

No earlier finding is obsolete. No new findings (the next ID would be CR-8).

**Upstream issue (for the orchestrator, unchanged from v1.0 but now handled)**:
architecture v1.0 section 9 and DD-6 still name `Referrer-Policy: no-referrer`, while
the code sends `same-origin` (deviation D-5, the user's code-only choice). The code
is right and the deviation is recorded; if the user wants the documents to agree, a
later architecture revision can adopt `same-origin`. No action is needed for this
story to proceed.

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Review of implementation v1.0 at bcc8933 | Code review agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
| 1.1 | 2026-12-09 | Re-review of implementation v1.1 at 1b905c8: CR-1 resolved, CR-2 to CR-7 open, no new findings; verdict Ready with minor changes | Code review agent |
| 1.1 | 2026-12-09 | Approved | Vivek Sharma |
