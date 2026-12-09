---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: review
status: Approved               # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
  - "04-implementation-plan/implementation-plan.md v1.0"
  - "05-implementation/implementation.md v1.0"
reviewed_commit: "bcc8933"
verdict: "Not ready"
blockers: 1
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
    calls: 3
    used_for: "python scripts/tool_usage.py, grep -n, sed -n"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "code-reviewer"
  - by: code-reviewer
    tool: Bash
    calls: 15
    used_for: "git rev-parse, git status, cat docs/sdlc/SHOP-151/05-implementation/implementation.md, cat docs/sdlc/SHOP-151/02-architecture/architecture.md, sed -n (+5 more)"
  - by: code-reviewer
    tool: Read
    calls: 2
    used_for: "bh4exggvh.txt, b27szfrma.txt"
  - by: code-reviewer
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/06-review/code-review.md"
  - by: orchestrator
    tool: AskUserQuestion
    calls: 1
    used_for: "1 question(s)"
---

# Code review: SHOP-151 — Add a delivery note to an order

## 1. Verdict

**Not ready.** The code is careful and well tested in process: the rules sit in a pure
validator and a service with an atomic conditional `UPDATE`, every value is escaped
through one helper, and all 107 tests pass. One defect stops the app working in a
real browser: the app sends `Referrer-Policy: no-referrer`, and under that policy
browsers send `Origin: null` on every form POST, which the DR-4 Origin check rejects
with 403 (CR-1). Sign-in, placing an order, saving or clearing a note and dispatch all
fail in a browser, although every test passes because no test sends a browser-like
`Origin`. The fix is a one-line header change plus tests. The remaining findings are
one Minor (no `Host` check, so DNS rebinding gets round the localhost-only binding)
and five Notes.

| Blocker | Major | Minor | Note |
| --- | --- | --- | --- |
| 1 | 0 | 1 | 5 |

## 2. Scope

- **Reviewed**: `23` files under `shop/` at commit `bcc8933`
  (`git diff main...bcc8933 -- shop/`), implementation v1.0. All files in the
  implementation's "Files changed" table were read in full. Checked against
  requirements v1.0, architecture v1.0, design review v1.0 (DR-1 to DR-7) and
  implementation plan v1.0 (IT-1 to IT-13).
- **Accepted decisions** (graded only for new problems): R-1 (no real
  authentication or CSRF token; Origin/Referer check added), R-3 (separate `shop/`
  test command), R-4 (Unicode Cf characters allowed), A-8 (line breaks at the ends of
  a note are trimmed), and deviations D-1 to D-4. None of them is re-graded. CR-1 and
  CR-2 are new problems in how the DR-4 Origin check works, not a re-grading of R-1.
- **Not reviewed**: the browser smoke test (architecture section 14), which belongs to
  phase 7. Pipeline-tooling commits on the branch (they don't touch `shop/`).

## 3. Automated checks

| Check | Command | Result |
| --- | --- | --- |
| Tests (`shop/`) | `python -m unittest discover -s shop/tests -t .` | 107 passed, 0 failed, 0 skipped (`Ran 107 tests in 2.557s OK`, Python 3.10.6) |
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

Read-only probes run against the committed code (in process, no files written):

| Probe | Result |
| --- | --- |
| `POST /signin` with `Origin: null` (what a browser sends under `no-referrer`) | 403 "Cross-site request rejected." |
| `GET /support/orders` with `Host: evil.example:8000` | 200 |
| `POST /signin` with `Host` and `Origin` both `evil.example:8000` (DNS rebinding) | 303, cookie set |
| `POST /signin` with `Content-Type: text/plain` | 303 |
| `normalise_note("a b")` | accepted unchanged |

## 4. Findings

| ID | Severity | Area | Where | Finding | Fix |
| --- | --- | --- | --- | --- | --- |
| CR-1 | Blocker | Correctness / Security | `shop/web.py:40`, `shop/web.py:333-336` | Every response sends `Referrer-Policy: no-referrer`. Under that policy the Fetch standard has browsers send `Origin: null` on POST form submissions, same-origin included. `check_same_origin` rejects `null`, so every form in the app (sign-in, place order, save and clear note, dispatch) gets 403 in a browser. FR-2, FR-4 and FR-11 can't be used. The tests pass because `helpers.call` sends no `Origin`, so they only exercise the "non-browser client" branch. | Send `Referrer-Policy: same-origin` (same-origin POSTs then carry the real origin; cross-origin ones still get `null` and stay rejected). Keep rejecting `Origin: null`. Make `call()` send `Origin: http://127.0.0.1:8000` on POST by default, add a test that `Origin: null` gets 403, and update `test_web.py:126`. Record it as a deviation from architecture section 9. |
| CR-2 | Minor | Security | `shop/web.py:142-160`, `shop/web.py:326-349` | The `Host` header is never checked, and the Origin check compares against `Host` itself. A web page that uses DNS rebinding to point its own name at `127.0.0.1` passes the Origin check and can read `/support/orders/{id}` and `/delivery-sheet` (notes and addresses, personal data per NFR-3), sign in as any customer and change statuses. That gets round the localhost binding, which is R-1's main mitigation. | In `ShopApp.__call__`, accept only a `Host` of `127.0.0.1:<port>`, `localhost:<port>` or the configured `--host`, and answer 400 otherwise, before routing. Pass the allowed hosts from `serve()`/`create_app`. Add a test with `Host: evil.example:8000` for one GET and one POST. |
| CR-3 | Note | Security | `shop/web.py:352-376` | `read_form` parses every POST body as `application/x-www-form-urlencoded` whatever its `Content-Type`, so a `text/plain` or `multipart/form-data` body is accepted (or silently read as empty fields). With the Origin check fixed (CR-1) the CSRF impact is small. | Answer 415 when `CONTENT_TYPE` (without parameters) isn't `application/x-www-form-urlencoded`; one test. |
| CR-4 | Note | Correctness | `shop/notes.py:31` | U+2028 LINE SEPARATOR and U+2029 PARAGRAPH SEPARATOR (categories Zl and Zp) inside a note are accepted. BR-4 names Cc only, so this meets the rule as written, but A6 says "a note is a single line". Like R-4 (Cf), this is a gap in the rule, not in the code. | No change now. If it matters, a later story can extend BR-4 to Zl and Zp (one line in C-1 plus a test). |
| CR-5 | Note | Data / Maintainability | `shop/store.py:82` | `PRAGMA user_version = 1` is a literal next to the unused constant `SCHEMA_VERSION`, and it runs on every open. A later version-2 database opened by this code would be stamped back to 1. | Read `user_version` first and set it only when it is 0, using `SCHEMA_VERSION` (an `int`, so `f"PRAGMA user_version = {int(SCHEMA_VERSION)}"` is safe). |
| CR-6 | Note | Readability / Tests | `shop/tests/test_acceptance.py:23-51`, `shop/tests/test_nfr.py:264-285` | `place_ok`, `save_note`, `dispatch` and `three_views` are copied verbatim into both test files. | Move them into a mixin in `shop/tests/helpers.py`. |
| CR-7 | Note | Configuration and operations | `shop/__main__.py:41` | `--host 0.0.0.0` is accepted silently, which exposes the open support, sheet and dispatch pages to the network with no sign-in. | Log a warning at start-up when the host isn't a loopback address. |

## 5. Blocker and major findings in detail

### CR-1: Browsers send `Origin: null`, so every form POST gets 403 (Blocker)

- **Where**: `shop/web.py:40` (header), `shop/web.py:333-336` (check);
  `shop/tests/helpers.py:85-106` (test helper); `shop/tests/test_web.py:126`.
- **Evidence**:

  ```python
  ("Referrer-Policy", "no-referrer"),            # web.py:40, sent on every page
  ...
  origin = environ.get("HTTP_ORIGIN")
  if origin is not None:
      if origin.strip().lower() != expected:     # "null" != "http://127.0.0.1:8000"
          raise RequestRejected(403, MSG_CROSS_SITE, "cross_origin")
  ```

  The Fetch standard ("append a request `Origin` header") says that for a request
  whose method isn't GET or HEAD and whose mode isn't `cors`, a referrer policy of
  `no-referrer` sets the serialized origin to `null`. A form submission is a
  `navigate` request that takes the policy of the page holding the form, which is
  `no-referrer` because every page carries this header. Chrome and Firefox follow
  this, so a same-origin form post arrives with `Origin: null`. The probe in
  section 3 shows that the app answers 403 to that request.
- **Why it matters**: in a browser nobody can sign in, place an order (FR-2), add,
  change or clear a note (FR-4, AC-6), or change a status (FR-11). The story's
  feature only works for scripts that send no `Origin`. The tests can't see it: the
  helper sends no `Origin` on POST, and the only `Origin` values tested are a
  foreign site and the exact origin. Phase 7's browser smoke test would hit it
  straight away.
- **Fix**:
  1. In `SECURITY_HEADERS`, use `("Referrer-Policy", "same-origin")`. Same-origin
     posts then carry `Origin: http://127.0.0.1:8000`, and cross-origin ones still
     get `null` or the foreign origin, both rejected. No note text is ever in a
     URL, so sending the `Referer` to the same origin leaks nothing (NFR-3).
     `strict-origin-when-cross-origin` also works.
  2. Keep rejecting `Origin: null`. Don't add an exception for it: sandboxed
     frames and `data:` pages also send `null`.
  3. In `helpers.call`, send `HTTP_ORIGIN: http://127.0.0.1:8000` on POST by default,
     with an opt-out for the "no header" test, so the suite runs the browser path.
  4. Add `test_dr4_null_origin_rejected`, change `test_web.py:126` to the new
     value, and add a comment at `SECURITY_HEADERS` saying the policy must not be
     `no-referrer` while the Origin check exists.
  5. Record it as a deviation in `implementation.md`: architecture section 9 and DD-6
     name `no-referrer`. See the upstream issue in section 8.

## 6. Strengths

- **Atomic rule check with a clear error order**: `update_note` reads the order only
  to pick the error (404 → 403 → 409 → 400, DR-1), and the conditional
  `UPDATE ... AND customer_id=? AND status='placed'` decides the save. The race is
  tested with a stale first read (`test_conditional_update_race`), and the
  unreachable branch fails loudly instead of reporting a save (D-1).
- **Escaping in one place**: every dynamic value in `views.py` goes through `esc()`.
  URLs are built only from integer IDs with `:d`, and a no-script CSP backs it up.
  The NFR-1 inputs are tested on all three views and in the pre-filled `value`
  attribute.
- **Careful input handling**: strict UTF-8, including percent-encoded bytes (D-3);
  a 16 KB limit that never reads more than 16 KB + 1; rejection of duplicate fields;
  order IDs limited to 18 digits so SQLite never overflows; parameterised SQL only.
- **Privacy in logs**: the log carries only route templates, rule IDs and exception
  types. `QuietHandler` silences `wsgiref`'s own access line (DR-5). The NFR-3 test
  drives every rejection type and a 500 with distinctive text and checks both the
  logger and stderr.
- **Tests that prove the ACs**: one `test_ac<n>_` per AC through the WSGI app. AC-6
  posts the fields of the rendered Clear form (DR-2). Status changes go through
  `/dispatch` (FR-11). Stored state and times are checked, not only status codes,
  and the 250-character boundary uses emoji and CJK.
- **Python 3.10 pitfalls avoided**: explicit `strptime` formats instead of
  `fromisoformat` with `Z`, a `str` mixin instead of `StrEnum`, and stores closed
  before temporary folders are removed on Windows.

## 7. Review checklist

| # | Area | Result |
| --- | --- | --- |
| 1 | Correctness | Findings CR-1 (Blocker), CR-4 (Note). In process, every FR, AC and BR is implemented as specified, including the edge cases (250/251, trimming, clear, re-save, precedence). |
| 2 | Conformance to architecture and plan | Pass. Components C-1 to C-7, IF-1 to IF-8, the data model and DD-1 to DD-13 are followed; IT-1 to IT-13 are done as planned. D-1 to D-4 are justified. The `no-referrer` value comes from architecture section 9 and is the root of CR-1. |
| 3 | Security | Findings CR-1, CR-2 (Minor), CR-3 (Note). Ownership is checked on every customer route (IDOR covered), output escaping, parameterised SQL, cookie flags, no secrets. R-1 is accepted. |
| 4 | Errors and resilience | Pass. Every error row in requirements section 8 maps to a status and message. 500 handler with no details leaked. Note saves are idempotent in content. |
| 5 | Data and concurrency | Pass, with CR-5 (Note). CHECK constraints, one transaction per write, a conditional UPDATE for the race, indexes on `status` and `customer_id`. |
| 6 | Tests | Pass, but see CR-1: the test helper never sends a browser-like `Origin`, which is how CR-1 got through. CR-6 (Note). Assertions are meaningful; failure paths and the race are covered. |
| 7 | Readability and maintainability | Pass, with CR-6 (Note). Small modules, docstrings that cite rule IDs, no dead code. |
| 8 | Performance | Pass. NFR-4 measured at about 5 ms and 16 ms against 200 ms and 1 s. Indexed queries; the sheet is one query. |
| 9 | Configuration and operations | Pass, with CR-7 (Note). DB path `--db` > `SHOP_DB_PATH` > package default; logging to stderr; nothing machine-specific hard-coded. |
| 10 | Repository hygiene | Pass. Only `.py`, `README.md` and `.gitignore` are tracked under `shop/`; `var/` and `*.sqlite3` are ignored; no third-party dependencies; no real personal data. |

## 8. Earlier findings

None. This is the first review.

**Upstream issue (for the orchestrator)**: architecture v1.0 section 9 and DD-6 name
`Referrer-Policy: no-referrer`, and the plan (IT-7, from DR-4) added an Origin check.
Together they reject every browser form post (CR-1). The fix can be made in code as a
recorded deviation. If the user prefers the documents to agree, architecture
section 9 needs a revision.

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Review of implementation v1.0 at bcc8933 | Code review agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
