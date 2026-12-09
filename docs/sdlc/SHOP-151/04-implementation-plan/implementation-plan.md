---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: implementation-plan
status: Approved               # Draft | Approved
version: "1.0"
inputs:
  - "01-requirements/requirements.md v1.0"
  - "02-architecture/architecture.md v1.0"
  - "03-design-review/design-review.md v1.0"
tasks: 13
milestones: 3
prepared_by: Planning agent (/implementation-plan skill)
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
    used_for: "planner"
  - by: planner
    tool: Bash
    calls: 4
    used_for: "git status, grep -n, ls tests, python scripts/trace_check.py"
  - by: planner
    tool: Read
    calls: 3
    used_for: "docs/sdlc/SHOP-151/03-design-review/design-review.md, docs/sdlc/SHOP-151/01-requirements/requirements.md, docs/sdlc/SHOP-151/02-architecture/architecture.md"
  - by: planner
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/04-implementation-plan/implementation-plan.md"
  - by: planner
    tool: Edit
    calls: 1
    used_for: "docs/sdlc/SHOP-151/04-implementation-plan/implementation-plan.md"
  - by: orchestrator
    tool: AskUserQuestion
    calls: 1
    used_for: "1 question(s)"
---

# Implementation plan: SHOP-151 — Add a delivery note to an order

## 1. Summary

The plan builds the new standard-library package `shop/` from the bottom up, in 13
tasks and 3 milestones. **M1** (IT-1 to IT-4) builds the domain core: model, SQLite
store, note validation and order service. At the end of M1 every business rule BR-1 to
BR-9 has unit tests that pass, and no web code exists yet. **M2** (IT-5 to IT-10) adds
the HTML views, the stand-in identity and the WSGI app with all routes IF-1 to IF-7.
At the end of M2, `python -m shop` serves a working app on `127.0.0.1`. **M3** (IT-11
to IT-13) adds one acceptance test per AC (AC-1 to AC-12), the NFR tests and
`shop/README.md`. The three Minor design review findings are settled by tasks:
DR-1 in IT-4 and IT-8, DR-2 in IT-5 and IT-8, DR-3 in IT-6 and IT-7. The four Notes
(DR-4 to DR-7) are also handled, because each is cheap (section 6).

## 2. Environment and commands

All commands run from the repository root.

| Item | Value |
| --- | --- |
| Code location | `shop/` (package), tests in `shop/tests/` (DD-10) |
| Language and versions | Python 3.10+ (3.10.6 on this machine), standard library only. Do not use 3.11+ features: no `enum.StrEnum`, no `datetime.UTC` (use `timezone.utc`), and no `datetime.fromisoformat` on strings ending in `Z` (3.10 rejects them; see IT-1). |
| Install | None. There are no third-party dependencies and no `requirements.txt`. A virtual environment is optional. |
| Run tests | `python -m unittest discover -s shop/tests -t .` (DD-10, R-3, accepted by the user). The pipeline's own tests still run with `python -m unittest discover tests`, and both commands must pass. |
| Run the app | `python -m shop [--host 127.0.0.1] [--port 8000] [--db PATH]`, then open `http://127.0.0.1:8000/signin` |
| Test doubles | No external services exist (NFR-2). Tests use: a temporary SQLite file created with `tempfile.TemporaryDirectory()`. On Windows this is under `%TEMP%`, outside the OneDrive folder (R-6, DR-6). They also use a steppable `FakeClock` and in-process WSGI calls built with `wsgiref.util.setup_testing_defaults` (no sockets). All of these live in `shop/tests/helpers.py`. |
| Environment variables | `SHOP_DB_PATH`: optional, the database file path; `--db` overrides it, and the default is `<package dir>/var/shop.sqlite3` (DR-7). No other variables. No secrets exist. |

Files the implementer must not create: anything outside `shop/` and
`docs/sdlc/SHOP-151/05-implementation/`. The root `.gitignore` already ignores
`*.sqlite3`. `shop/.gitignore` (ignoring `var/`) is still added, as the architecture
says.

## 3. Milestones

| Milestone | Tasks | Runnable result |
| --- | --- | --- |
| M1 Domain core | IT-1 to IT-4 | `python -m unittest discover -s shop/tests -t .` passes with model, store, validation and service tests. Every BR has a named unit test (NFR-6). There is no web code yet. |
| M2 Web app | IT-5 to IT-10 | `python -m shop` serves sign-in, placing an order, the customer view and note editing, the delivery sheet, the support view and dispatch on `127.0.0.1:8000`. Route-level tests pass. |
| M3 Acceptance, NFRs, docs | IT-11 to IT-13 | One acceptance test per AC (AC-1 to AC-12) and the NFR-1 to NFR-5 tests pass. `shop/README.md` documents how to run the app and the tests and what the stand-ins are. |

## 4. Tasks

| ID | Task | Implements | Delivers | Depends on |
| --- | --- | --- | --- | --- |
| IT-1 | Package skeleton, order model and SQLite store | T-1, C-2, C-3 | FR-1, FR-5 (store part), FR-7 (columns), BR-3 (DB backstop) | — |
| IT-2 | Note validation | T-2, C-1, IF-8 (`normalise_note`) | FR-3, BR-1, BR-2, BR-3, BR-4, BR-5, BR-9, NFR-5, NFR-6, NFR-7; AC-3, AC-4, AC-5 (unit) | IT-1 |
| IT-3 | Order service: placement, queries and status | T-3, C-4, IF-8 | FR-2, FR-7, FR-8, FR-9, FR-11, BR-1, BR-8; AC-1, AC-2 (unit) | IT-1, IT-2 |
| IT-4 | Order service: update note, with error precedence (DR-1) | T-3, C-4, IF-8 | FR-3, FR-4, FR-5, FR-6, FR-7, BR-6, BR-7, BR-8; AC-6, AC-7, AC-8 (unit) | IT-3 |
| IT-5 | HTML views and escaping helper | T-4, C-7 | FR-8, FR-9, FR-10, BR-5, NFR-1 (unit); DR-2 (Clear form markup) | IT-1 |
| IT-6 | Stand-in identity | T-5, C-5, IF-1 (cookie part) | BR-7 (gate), A1; DR-3 | IT-1 |
| IT-7 | WSGI core and sign-in routes | T-5, C-6, IF-1 | NFR-3 (request logging), DR-3 (sign-in tests), DR-4 (Origin check) | IT-5, IT-6 |
| IT-8 | Customer routes: place, view, change and clear the note | T-5, C-6, IF-2, IF-3, IF-4 | FR-2, FR-3, FR-4, FR-5, FR-6, FR-10; DR-1, DR-2 | IT-4, IT-7 |
| IT-9 | Delivery sheet, support view and dispatch routes | T-5, C-6, IF-5, IF-6, IF-7 | FR-8, FR-9, FR-10, FR-11 | IT-4, IT-7 |
| IT-10 | Entry point, database path and server logging | T-5, C-6 | NFR-2 (bind 127.0.0.1), NFR-3; DR-5, DR-7 | IT-8, IT-9 |
| IT-11 | Acceptance tests AC-1 to AC-12 | T-6 | AC-1 to AC-12 | IT-10 |
| IT-12 | NFR tests | T-6 | NFR-1, NFR-2, NFR-3, NFR-4, NFR-5; DR-6 | IT-10 |
| IT-13 | README | T-7 | NFR-6 (test command), DD-10, R-1, R-2, R-6; DR-7 (documented) | IT-10 |

### IT-1: Package skeleton, order model and SQLite store

- **Files**: `shop/__init__.py`, `shop/.gitignore` (`var/`), `shop/models.py`,
  `shop/errors.py`, `shop/store.py`, `shop/tests/__init__.py`,
  `shop/tests/helpers.py`, `shop/tests/test_store.py`.
- **Steps**:
  - `models.py`: `OrderStatus(str, Enum)` with the four values and a `label`
    property ("Placed", "Out for delivery", "Delivered", "Cancelled"), and the
    frozen dataclass `Order`, exactly as in architecture section 5.
  - `errors.py`: `ShopError(Exception)` with `rule` and `message`, and the
    subclasses `NoteValidationError`, `InvalidAddressError`, `OrderNotFound`,
    `NotOrderOwner` and `NoteLocked` (which carries `status`). The architecture
    names these classes (IF-8) but not their module. Putting them in one module
    avoids an import cycle between `notes.py` and `service.py`.
  - `store.py`: `OrderStore(path)`. It creates the parent folder if it is missing
    (DR-7), connects with `sqlite3`, and creates the `orders` table with the CHECK
    constraints and the two indexes from architecture section 5 using
    `IF NOT EXISTS`. It then sets `PRAGMA user_version = 1`. Methods, all with `?`
    parameters and each write in a `with conn:` transaction:
    `create(customer_id, delivery_address, note, note_updated_at, created_at) -> Order`,
    `get(order_id) -> Order | None`, `list_by_customer(customer_id)`, `list_all()`,
    `list_by_status(status)` (ordered by `order_id`),
    `set_status(order_id, status) -> bool`,
    `update_note_if_placed(order_id, customer_id, note, updated_at) -> bool` (the single
    conditional `UPDATE` of DD-5; True when `rowcount == 1`), and `close()`.
  - Times: write with `dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")`
    and read with `datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)`.
    Python 3.10's `fromisoformat` rejects the `Z` suffix.
  - `tests/helpers.py`: `FakeClock` (starts at a fixed UTC time, `advance(seconds)`,
    and optionally steps by 1 s on each call) and `temp_store()` (a context manager
    that yields an `OrderStore` on a file in a `TemporaryDirectory` and closes it
    before cleanup, so that Windows can delete the file).
- **Tests**: `shop/tests/test_store.py`:
  - create and get round-trip all fields, including `None` note and time, and a
    non-Latin note;
  - `list_by_status` returns only matching orders in ID order;
  - `update_note_if_placed` returns False and changes nothing for a wrong customer, for
    a non-Placed status and for an unknown ID;
  - the DB CHECK rejects a 251-character note and an unknown status inserted directly
    (`sqlite3.IntegrityError`);
  - `PRAGMA user_version` is 1, and opening the store twice on the same file works;
  - a path in a folder that doesn't exist yet is created.
- **Definition of done**: `python -m unittest discover -s shop/tests -t .` passes.
  `grep -n "execute(f\|% (" shop/store.py` finds no string-built SQL.

### IT-2: Note validation

- **Files**: `shop/notes.py`, `shop/tests/test_notes.py`.
- **Steps**: `normalise_note(raw: str | None) -> str | None` and the message
  constants, exactly as in architecture section 8:
  - `None` or `strip()` == "" → `None` (BR-1, BR-2);
  - `len(trimmed) > 250` → `NoteValidationError("BR-3", "The delivery note can be at most 250 characters (you entered N).")`;
  - any `unicodedata.category(ch) == "Cc"` → `NoteValidationError("BR-4", "The delivery note must be a single line of text without line breaks, tabs or other control characters.")`;
  - otherwise return the trimmed string unchanged: no escaping, no normalisation and no
    other blacklist (BR-5, BR-9).

  Order of checks: trim, then length, then control characters (A-8). The module does
  no I/O and no logging.
- **Tests**: `shop/tests/test_notes.py`, with at least one test per rule named after
  it (NFR-6):
  - `test_br1_none_empty_whitespace_is_no_note`;
  - `test_br2_trims_leading_trailing` ("  Leave with number 12  ");
  - `test_br2_trailing_newline_trimmed` (A-8);
  - `test_br3_250_accepted` and `test_br3_251_rejected`, which use ASCII and also a
    250-code-point string with emoji and CJK; the 251 message contains "250" and
    "251";
  - `test_br3_length_counted_after_trim`;
  - `test_br4_internal_newline_rejected`, `test_br4_internal_tab_rejected` and
    `test_br4_other_cc_rejected` (`\x00`, `\x7f`, `\x85`);
  - `test_br5_markup_and_quotes_kept_verbatim`, with the four NFR-1 inputs and
    `<script>alert(1)</script> & "gate"`;
  - `test_br9_any_script_unchanged` ("門の横 🚪 Côté jardin" and the three NFR-5
    strings).
- **Definition of done**: the test command passes, and each of BR-1 to BR-5 and BR-9
  has a test whose name starts `test_br<n>_`.

### IT-3: Order service: placement, queries and status

- **Files**: `shop/service.py`, `shop/tests/test_service.py`.
- **Steps**: `OrderService(store, clock=default_utc_now)` with `place_order`,
  `list_customer_orders`, `get_customer_order` (`OrderNotFound` if missing,
  `NotOrderOwner` if another customer's), `get_order`, `list_orders`, `set_status`
  (`OrderNotFound` if missing) and `delivery_sheet` (Out for delivery, ordered by ID).
  - `place_order` validates the address first (A-2: trimmed, required, at most 200
    characters, no Cc characters → `InvalidAddressError` with a user message), then
    the note through `normalise_note`. It takes one `now = clock()` and creates the
    order with `created_at = now` and `delivery_note_updated_at = now if note else None`
    (BR-8, DD-9).
  - Nothing is written when either check fails.
- **Tests**: `shop/tests/test_service.py`:
  - `test_br8_placement_with_note_sets_time_equal_created_at` (AC-1 unit);
  - `test_br1_br8_placement_without_note_has_no_time`, for `None`, `""` and `"   "`
    (AC-2 unit);
  - `test_placement_invalid_note_creates_no_order`: 251 characters and an internal
    newline, with `list_orders()` empty afterwards (AC-3 at placement);
  - `test_invalid_address_creates_no_order`;
  - `get_customer_order` raises `OrderNotFound` and `NotOrderOwner`;
  - `set_status` allows any transition (A-3), and raises `OrderNotFound` for an
    unknown ID;
  - `delivery_sheet` returns only Out for delivery orders, in ID order.
- **Definition of done**: the test command passes. The service imports nothing from
  `shop.web` or `shop.views` (DD-4).

### IT-4: Order service: update note, with error precedence (DR-1)

- **Files**: `shop/service.py`, `shop/tests/test_service.py`.
- **Steps**: `update_note(customer_id, order_id, note)` checks in this fixed order,
  which settles DR-1:
  1. `store.get(order_id)` is `None` → `OrderNotFound` (404);
  2. owner differs → `NotOrderOwner` (403);
  3. status is not Placed → `NoteLocked(status)` with "The delivery note can no
     longer be changed because the order is <label>." (409);
  4. `normalise_note(note)` → `NoteValidationError` (400);
  5. `store.update_note_if_placed(order_id, customer_id, value, clock())`. If it
     returns False (the status or owner changed in between), re-read and raise the
     error that step 1, 2 or 3 now gives. The conditional `UPDATE` (DD-5) is still
     the authority for the save.
  6. Return the re-read order.

  A rejected request writes nothing. It still reads the order first. This replaces
  the wording "validation runs before any database access" in architecture section 7,
  as the design review allowed (DR-1).
  - Every successful save sets the time, including clearing (value `None`) and
    re-saving the same text (A-4).
- **Tests**: `shop/tests/test_service.py`:
  - `test_br6_locked_for_each_non_placed_status`: Out for delivery, Delivered and
    Cancelled; change and clear both raise `NoteLocked`; note and time unchanged
    (AC-7);
  - `test_br7_non_owner_rejected` (AC-8);
  - `test_br8_change_and_clear_update_time`: with the clock advanced, the time moves
    on each save; clearing sets note `None` and a new time (AC-6);
  - `test_br8_rejected_save_keeps_time`;
  - `test_br8_resave_same_text_updates_time` (A-4);
  - `test_dr1_precedence`: an unknown ID with an invalid note → `OrderNotFound`; a
    non-owner with a 251-character note → `NotOrderOwner`; an Out for delivery order
    with a 251-character note → `NoteLocked`; owner + Placed + invalid note →
    `NoteValidationError`;
  - `test_conditional_update_race`: patch `store.get` so that the first read shows
    Placed while the stored status is Out for delivery; the save is refused and
    raises `NoteLocked`.
- **Definition of done**: the test command passes. BR-6, BR-7 and BR-8 each have a
  `test_br<n>_` test. `test_dr1_precedence` covers all four precedence cases.

### IT-5: HTML views and escaping helper

- **Files**: `shop/views.py`, `shop/tests/test_views.py`.
- **Steps**:
  - Add one helper, `esc(value) = html.escape(str(value), quote=True)`. Every
    dynamic value goes through it and appears only in element text or double-quoted
    attributes (DD-6). Each page has `<meta charset="utf-8">`.
  - Write render functions returning `str` for: sign-in (form and current customer);
    new order (with entered values and messages); customer order list; customer order
    page; delivery sheet; support list (with a GET lookup form); support order page;
    dispatch; and an error page (status message only, no order details).
  - Show "No note" when the note is `None`. On the delivery sheet with no orders,
    show "No orders out for delivery.". Format times as `YYYY-MM-DD HH:MM:SS UTC`,
    and "—" when there is none (A-7).
  - Customer order page, which settles DR-2. When the order is Placed it has two
    separate forms, both posting to `/orders/{id}/note`:
    - a **Save** form containing only `<input type="text" name="note" value="…">` (no
      `maxlength`, DD-8) and a submit button without a `name`;
    - a **Clear** form containing only `<input type="hidden" name="note" value="">`
      and a submit button without a `name`.

    Each form therefore sends exactly one `note` field. When the order is not Placed,
    the page shows the locked message and no form.
  - The support and delivery sheet pages have no `method="post"` form and no link to a
    `/note` route.
- **Tests**: `shop/tests/test_views.py`:
  - every page renders the four NFR-1 inputs escaped (the escaped form is present and
    the raw `<script`, `<b>`, `<img` are absent), including the pre-filled `value`
    attribute;
  - "No note" and "No orders out for delivery." appear where they should;
  - `test_dr2_each_note_form_sends_one_note_field`: parse the customer page with
    `html.parser.HTMLParser`, and assert that it has exactly two forms posting to
    `/orders/{id}/note`, that each has exactly one named field, `note`, and that the
    Clear form's value is "";
  - a non-Placed order page has no form;
  - the support page has no `method="post"`;
  - the time is formatted with "UTC".
- **Definition of done**: the test command passes. In `views.py`, every
  interpolation of a dynamic value goes through `esc` (checked by reading the code in
  review).

### IT-6: Stand-in identity (DR-3)

- **Files**: `shop/identity.py`, `shop/tests/test_identity.py`.
- **Steps**:
  - `valid_customer_id(s)` uses the regex `^[A-Za-z0-9_-]{1,64}$` with `fullmatch`.
  - `current_customer(environ) -> str | None` parses `HTTP_COOKIE` by splitting on
    `;` and taking the first `shop_customer` pair. It does not use
    `http.cookies.SimpleCookie`, which silently stops at bad tokens. It returns the
    value only if valid, and `None` otherwise.
  - `signin_cookie(customer_id)` returns the `Set-Cookie` header value
    `shop_customer=<id>; Path=/; HttpOnly; SameSite=Lax`, and `signout_cookie()`
    returns the same with `Max-Age=0`.
  - The module docstring marks it as a stand-in that the sign-in story replaces
    (R-2).
- **Tests**: `shop/tests/test_identity.py`, the DR-3 list:
  - each of these gives `None`: no cookie header; a header without `shop_customer`;
    an empty value; 65 characters; a value containing `;`, a space or non-ASCII
    (`cüst`); and a quoted value;
  - a 64-character ID and `cust-a_1` are accepted;
  - several cookies in one header (`a=1; shop_customer=cust-a; b=2`) give `cust-a`;
  - the cookie flags in `signin_cookie` are exact.
- **Definition of done**: the test command passes, and every DR-3 case listed in the
  design review has a test.

### IT-7: WSGI core and sign-in routes

- **Files**: `shop/web.py`, `shop/tests/helpers.py` (WSGI call helper),
  `shop/tests/test_web.py`.
- **Steps**: `create_app(service) -> WSGI callable` with:
  - **Routing**: a regex route table. Order IDs match `\d{1,18}`, so anything else,
    including an integer too large for SQLite, gives 404 and no `OverflowError`.
  - **Form parsing** (POST only):
    - a body over 16 KB (`CONTENT_LENGTH`, read at most 16 KB + 1) → 413;
    - `body.decode("utf-8")` failing → 400;
    - `urllib.parse.parse_qsl(..., keep_blank_values=True)`;
    - any field repeated → 400.
  - **Error mapping** (DD-13), from `ShopError` subclasses: validation 400, not
    owner 403, not found 404, locked 409.
  - **303 redirects** after a successful POST.
  - **Security headers on every response**, redirects and errors included: CSP,
    `X-Content-Type-Options` and `Referrer-Policy`, as in architecture section 9.
  - **Top-level handler**: catches anything else, returns 500 "Something went wrong.
    Please try again." and logs the exception type and traceback (no bodies).
  - **Request log** on logger `shop`: method, route template, status and duration in
    ms. Rejection logs give the rule ID and route only (DD-11).
  - **Origin check** (DR-4): a POST whose `Origin` header is present and is not
    `http://<HTTP_HOST>` gets 403 "Cross-site request rejected." When `Origin` is
    absent, the same check applies to the `Referer` header's scheme and host if that
    header is present. When both are absent, the POST is allowed (non-browser clients
    and the tests).
  - **IF-1**: `GET /signin`, `POST /signin` (bad ID → 400 with the A-1 message and no
    `Set-Cookie`), and `POST /signout`.
  - `tests/helpers.py` gets `call(app, method, path, form=None, cookie=None, headers=None)`,
    which builds the environ with `setup_testing_defaults` and returns status, headers
    and decoded body.
- **Tests**: `shop/tests/test_web.py`:
  - sign-in success sets the cookie and redirects 303 to `/orders`;
  - `test_dr3_signin_bad_id_400_no_cookie`, for empty, 65 characters and `a;b`;
  - a customer route with no cookie, or with an invalid cookie, gives 303 to
    `/signin` (DR-3);
  - sign-out clears the cookie;
  - 413 for a 17 KB body; 400 for invalid UTF-8; 400 for a duplicate `note` field;
  - 404 for `/orders/abc` and `/orders/99999999999999999999`;
  - security headers are present on 200, 303, 404 and 500 responses (500 forced with a
    service stub that raises);
  - `test_dr4_foreign_origin_rejected`, `test_dr4_same_origin_allowed`,
    `test_dr4_foreign_referer_rejected` and `test_dr4_no_origin_allowed`.
- **Definition of done**: the test command passes. `web.py` contains no rule logic
  (no length, status or owner checks); those stay in C-1 and C-4 (DD-4).

### IT-8: Customer routes: place, view, change and clear the note

- **Files**: `shop/web.py`, `shop/tests/test_web.py`.
- **Steps**:
  - **IF-2**: `GET /orders/new` and `POST /orders`. A 400 re-shows the form with the
    entered address and note (escaped) and the message. A success gives 303 to
    `/orders/{id}`.
  - **IF-3**: `GET /orders` and `GET /orders/{id}`, both through
    `get_customer_order`, so 404 and 403 come before any order details are rendered.
  - **IF-4**: `POST /orders/{id}/note` calls `update_note`. The errors map as in
    IT-4's precedence: 404, 403 (error page without order details), 409 (order page
    with the locked message, no form), and 400. A 400 re-shows the order page, built
    from `get_customer_order` (owner already confirmed), with the entered value and
    the message. This settles DR-1 on the web side.
  - Clear arrives as `note=""` from the Clear form and needs no special code
    (DR-2).
  - Rejections log only the rule ID and route.
- **Tests**: `shop/tests/test_web.py`:
  - placing with an invalid note → 400, entered value re-shown and escaped, order
    count unchanged;
  - `test_dr1_non_owner_invalid_note_403_no_details`: `cust-b` posts 251 characters
    to `cust-a`'s order → 403, and the body contains neither the note nor the address
    nor the status label;
  - `test_dr1_locked_invalid_note_409`: an Out for delivery order, a 251-character
    note → 409;
  - `test_dr1_unknown_order_invalid_note_404`;
  - `test_dr2_clear_posts_rendered_form_fields`: GET the order page, extract the Clear
    form's fields with the IT-5 parser, POST exactly those → 303, note `None`;
  - a 400 on update re-shows the page with the message and the stored note unchanged.
- **Definition of done**: the test command passes, and all three DR-1 web variants
  and the DR-2 round-trip test pass.

### IT-9: Delivery sheet, support view and dispatch routes

- **Files**: `shop/web.py`, `shop/tests/test_web.py`.
- **Steps**:
  - **IF-5**: `GET /delivery-sheet`.
  - **IF-6**: `GET /support/orders`, with `?order_id=` lookup redirecting or
    rendering `/support/orders/{id}`, and `GET /support/orders/{id}`, with 404
    "Order not found.".
  - **IF-7**: `GET /dispatch` and `POST /dispatch/orders/{id}/status`. An unknown
    status gives 400 (checked against `OrderStatus` before the service is called),
    an unknown order 404, and a success 303 to `/dispatch`. The docstrings mark
    `/dispatch` as a stand-in (R-2).
  - None of these routes needs the cookie. None of them can change a note: the route
    table has no `/note` route outside `/orders/{id}/note`.
- **Tests**: `shop/tests/test_web.py`:
  - the sheet lists only Out for delivery orders, and shows the empty message when
    there are none;
  - support view fields, and 404;
  - dispatch: change status → 303, and the sheet reflects it; unknown status → 400;
    unknown order → 404;
  - `POST /support/orders/{id}` and `POST /delivery-sheet` → 405 or 404 (no write
    route).
- **Definition of done**: the test command passes, and every route in IF-1 to IF-7 is
  covered by at least one test in `test_web.py`.

### IT-10: Entry point, database path and server logging

- **Files**: `shop/__main__.py`, `shop/web.py` (`serve()` and handler),
  `shop/tests/test_main.py`.
- **Steps**:
  - `__main__.py` parses `--host` (default `127.0.0.1`), `--port` (default 8000) and
    `--db`. It configures logging on `shop` to stderr at INFO and calls `serve()`.
  - **DB path** (DR-7): `--db`, else `SHOP_DB_PATH`, else
    `Path(shop.__file__).parent / "var" / "shop.sqlite3"`. The path never depends on
    the working directory, and the store creates the folder (IT-1). The resolved path
    is logged once at start-up; the path is not personal data.
  - **Server logging** (DR-5): `serve()` uses `wsgiref.simple_server.make_server` with
    a `QuietHandler(WSGIRequestHandler)` subclass whose `log_message` does nothing.
    The app's own metadata log (IT-7) is the only access log, so the request line and
    query string never reach stderr.
  - `wsgiref`'s default single-threaded server is kept (A-5).
- **Tests**: `shop/tests/test_main.py`:
  - `resolve_db_path` honours `--db` over `SHOP_DB_PATH` over the default, and the
    default is under the package folder whatever the current working directory is;
  - `test_dr5_handler_log_message_silent`: call `QuietHandler.log_message` on an
    instance made with `object.__new__` (no socket), with a sentinel string, while
    capturing stderr and the `shop` logger; the sentinel does not appear;
  - `build_parser().parse_args([])` gives host `127.0.0.1`.
- **Definition of done**: the test command passes. Running `python -m shop --db
  "%TEMP%/shop-smoke.sqlite3"` by hand starts the server and serves `/signin`. This
  is recorded in `05-implementation/implementation.md`, not automated.

### IT-11: Acceptance tests AC-1 to AC-12

- **Files**: `shop/tests/test_acceptance.py`.
- **Steps**: write one test method per AC, named `test_ac<n>_…`. Each follows the AC's
  Given/When/Then through the WSGI app (`create_app` over a temp store and
  `FakeClock`) as in architecture section 14. Status changes go through IF-7
  (dispatch), not the store, so FR-11 is exercised. Assertions read stored state
  through the service.
- **Tests**: see section 5. Each AC is one method, with sub-cases as `subTest`.
- **Definition of done**: the test command passes, and `test_acceptance.py` has
  exactly one `test_ac<n>_` method for each of AC-1 to AC-12.

### IT-12: NFR tests (DR-6)

- **Files**: `shop/tests/test_nfr.py`.
- **Steps and tests**:
  - **NFR-1**: for each of the four inputs, save the note, then render the customer
    view, the support view and (after dispatch to Out for delivery) the delivery
    sheet. Assert that the escaped form is present and the raw markup absent, and
    that the CSP header with `default-src 'none'` is present.
  - **NFR-2**: patch `socket.socket.connect` and `socket.create_connection` to raise,
    then run a full flow: sign in, place, change the note, dispatch, the sheet and the
    support view. A static check reads every `shop/**/*.py` file and asserts that none
    imports `urllib.request`, `http.client`, `smtplib` or `ftplib`.
  - **NFR-3**: attach a handler to the `shop` logger at DEBUG and redirect
    `sys.stderr`. Run the full flow, including one rejection of each type and one
    forced 500, with distinctive note and address texts. Assert that no note or
    address text appears in the captured output.
  - **NFR-4** (DR-6): seed 500 Out for delivery orders in a temp database (under
    `%TEMP%`, outside OneDrive). Time `update_note` and `GET /delivery-sheet` 5 times
    each with `time.perf_counter`, and compare the **best** run with 200 ms and 1 s.
    The failure message includes all measured times.
  - **NFR-5**: round-trip `Côté jardin`, `門の横` and `🚪 side door` through IF-4.
    Assert that they are stored identically and appear unchanged in all three views,
    and that the response body decodes as UTF-8 with `charset=utf-8` in the
    `Content-Type`.
- **Definition of done**: the test command passes, and it passes three times in a
  row on this machine (the timing test is stable).

### IT-13: README

- **Files**: `shop/README.md`.
- **Steps**: cover these points:
  - how to run the app (the command, the default host and port);
  - the database path rules and the advice to put `--db` outside the OneDrive folder
    (DR-7, R-6);
  - the test command `python -m unittest discover -s shop/tests -t .`, and that the
    root `python -m unittest discover tests` does not include `shop/` (R-3);
  - which parts are stand-ins (identity, `/dispatch`, open support and delivery sheet
    pages), with "not for deployment" (R-1, R-2);
  - the Origin check, and that there is no CSRF token (DR-4).
- **Tests**: none (documentation).
- **Definition of done**: following the README on a clean checkout runs the tests and
  starts the app without any other knowledge.

## 5. Test plan

The test command is `python -m unittest discover -s shop/tests -t .`.

| AC | Test (file :: name or description) | Level | Task |
| --- | --- | --- | --- |
| AC-1 | `test_acceptance.py :: test_ac1_place_with_note`: POST `/orders` as `cust-a` with "12 High St" and "Side gate is open" → 303. Status Placed, owner `cust-a`, note stored, and `delivery_note_updated_at == created_at == clock time`. Also `test_service.py :: test_br8_placement_with_note_sets_time_equal_created_at`. | Integration + Unit | IT-11, IT-3 |
| AC-2 | `test_acceptance.py :: test_ac2_place_without_note` (subTests: no field, `""`, `"   "`) → note `None` and time `None`. Also `test_service.py :: test_br1_br8_placement_without_note_has_no_time`. | Integration + Unit | IT-11, IT-3 |
| AC-3 | `test_acceptance.py :: test_ac3_length_limit`: a 250-code-point note (with emoji and CJK) is accepted unchanged at placement and on update. 251 gives 400 with "at most 250 characters (you entered 251)"; the order count is unchanged at placement, and the stored note is unchanged on update. Also `test_notes.py :: test_br3_250_accepted`, `test_br3_251_rejected`. | Integration + Unit | IT-11, IT-2 |
| AC-4 | `test_acceptance.py :: test_ac4_whitespace_trimmed`: save "  Leave with number 12  " → stored "Leave with number 12". Also `test_notes.py :: test_br2_trims_leading_trailing`. | Integration + Unit | IT-11, IT-2 |
| AC-5 | `test_acceptance.py :: test_ac5_control_chars_rejected`: with "Side gate" stored, save "Side\ngate" and "Side\tgate" → 400 with the single-line message, stored note still "Side gate". Also `test_notes.py :: test_br4_*`. | Integration + Unit | IT-11, IT-2 |
| AC-6 | `test_acceptance.py :: test_ac6_view_change_clear`: GET shows "Side gate is open". The change is stored and the time advances. **Clear posts the fields of the rendered Clear form** (DR-2): note `None`, and the time advances again. | Integration | IT-11 (IT-8 for DR-2) |
| AC-7 | `test_acceptance.py :: test_ac7_locked_after_out_for_delivery` (subTests: Out for delivery, Delivered, Cancelled, set via `/dispatch`): change, clear and **an invalid 251-character note** (DR-1) → 409 with the status label. Note and time unchanged; the page has no note form. | Integration | IT-11 (IT-4, IT-8) |
| AC-8 | `test_acceptance.py :: test_ac8_only_owner`: `cust-b` POSTs a valid note and **a 251-character note** (DR-1) to `cust-a`'s order → 403. The body has no note, address or status; note and time unchanged. GET by `cust-b` → 403 without the note. | Integration | IT-11 (IT-4, IT-8) |
| AC-9 | `test_acceptance.py :: test_ac9_delivery_sheet`: orders 1 (Out for delivery, note), 2 (Out for delivery, no note) and 3 (Placed, "Ring twice"). The sheet lists 1 and 2 with IDs and addresses, "Side gate is open" and "No note", and does not include "Ring twice" or order 3. With none out for delivery, it shows "No orders out for delivery.". | Integration | IT-11 |
| AC-10 | `test_acceptance.py :: test_ac10_support_view_read_only`: `/support/orders/{id}` shows the ID, status label, address, "Leave with number 12" and the time as `YYYY-MM-DD HH:MM:SS UTC`. There is no `method="post"` and no `/note` link. | Integration | IT-11 |
| AC-11 | `test_acceptance.py :: test_ac11_markup_shown_as_text`: save `<script>alert(1)</script> & "gate"`; it is stored identically. The customer view, support view and delivery sheet contain the escaped form and no raw `<script`. The CSP is present. Also `test_nfr.py` NFR-1 loop. | Integration | IT-11, IT-12 |
| AC-12 | `test_acceptance.py :: test_ac12_any_language`: save "門の横 🚪 Côté jardin"; it is stored identically and appears unchanged on all three views. Also `test_nfr.py` NFR-5 round-trip. | Integration | IT-11, IT-12 |

Other planned tests: per-rule unit tests BR-1 to BR-9 in `test_notes.py` and
`test_service.py` (NFR-6); BR-5 escaping in `test_views.py`; DR-3 identity tests in
`test_identity.py` and `test_web.py`; NFR-1 to NFR-5 in `test_nfr.py`. Verify phase
(manual, phase 7): the smoke test from architecture section 14. Run `python -m shop`
and use a browser to place an order, switch customers, dispatch, view the sheet, and
confirm that a `<script>` note does not run.

## 6. Design review findings

| Finding | Severity | Addressed by | Note |
| --- | --- | --- | --- |
| DR-1 | Minor | IT-4, IT-8, IT-11 | Fixed precedence on IF-4: 404, then 403, then 409, then 400. The service reads the order before validating, and the conditional `UPDATE` stays the authority for the save. A 400 re-shows the page only after the owner check. Tests: `test_dr1_precedence` (service) and three web variants. AC-7 and AC-8 include an invalid note. |
| DR-2 | Minor | IT-5, IT-8, IT-11 | Save and Clear are two separate forms. Clear posts only a hidden `note=""`, and the buttons have no `name`, so each post carries exactly one `note` field and the duplicate-field rule stays. Tests parse the rendered page and post exactly the Clear form's fields. |
| DR-3 | Minor | IT-6, IT-7 | C-5 unit tests cover a missing cookie, an empty value, 65 characters, `;`, a space, non-ASCII, a quoted value and several cookies in one header. Web tests: an invalid cookie gives 303 to `/signin`, and a bad `POST /signin` gives 400 with no `Set-Cookie`. |
| DR-4 | Note | IT-7, IT-13 | Handled. Cross-origin POSTs are rejected by an `Origin`/`Referer` check (403), which covers the cookie-less `/dispatch` and `/signin` routes. It is about 15 lines plus 4 tests. The README states that there is still no CSRF token. The R-1 wording in the architecture is not changed (an earlier phase's document). |
| DR-5 | Note | IT-10 | Handled. `QuietHandler` silences `wsgiref`'s own access log, so the `shop` logger's metadata-only line is the only access log. Tested without a socket. |
| DR-6 | Note | IT-1, IT-12 | Handled. The timing test uses a temp database under `%TEMP%` (outside OneDrive), compares the best of 5 runs, and reports all measured times when it fails. |
| DR-7 | Note | IT-1, IT-10, IT-13 | Handled. The default path is resolved from the package folder (not the working directory), the store creates the parent folder, the precedence is `--db` > `SHOP_DB_PATH` > default, and the README documents it. |

## 7. Traceability check

Output of `python scripts/trace_check.py SHOP-151 --plan`:

```
Traceability check for SHOP-151: FR 11, NFR 7, BR 9, AC 12, C 7, IF 8, DD 13, T 7
  OK  FRs/NFRs not in the traceability section: none
  OK  business rules the architecture never mentions: none
  OK  ACs without a planned test: none
  OK  requirement IDs cited but not defined in the requirements: none
  OK  C/IF/DD/T IDs cited but not defined in the architecture: none
  OK  components/interfaces not in the traceability section: none
  OK  C/IF/T IDs of the architecture not in the plan: none
  OK  ACs not in the plan: none
  OK  design review findings (not Notes) the plan doesn't mention: none
```

There are no gaps. A manual check confirms that every component (C-1 to C-7), every
interface (IF-1 to IF-8) and every work item (T-1 to T-7) is built by at least one
task (section 4). Each of BR-1 to BR-9 has a test named after it (IT-2, IT-3, IT-4).

## 8. Risks and open questions

| ID | Risk or question | Impact | Mitigation or owner |
| --- | --- | --- | --- |
| RK-1 | Python 3.10 pitfalls: `fromisoformat` rejects `Z`, there is no `StrEnum` and no `datetime.UTC`. | Code that works on 3.11+ fails on this machine. | Explicit formats in IT-1; environment row in section 2; tests run on 3.10.6. |
| RK-2 | The NFR-4 timing test is flaky on a busy machine or inside OneDrive (DR-6). | False failures in phases 5 to 7. | Temp database under `%TEMP%`, best of 5, measured times in the message; IT-12's definition of done requires 3 passing runs in a row. |
| RK-3 | Windows cannot delete an open SQLite file, so `TemporaryDirectory` cleanup fails. | Test errors on teardown. | `temp_store()` closes the store before cleanup (IT-1); web tests use the same helper. |
| RK-4 | The DR-4 Origin check rejects a legitimate request from a proxy or a different host name (for example `localhost` against `127.0.0.1`). | A manual tester sees 403. | The comparison uses the request's own `HTTP_HOST`, so the browser's address and the Origin agree. The README mentions it. |
| RK-5 | The `shop/` tests are not picked up by the documented root command (R-3, accepted). | Someone running only `python -m unittest discover tests` misses them. | The README and section 2 give both commands; later phases run both. |

Open questions: none.

## 9. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | First plan, from requirements v1.0, architecture v1.0 and design review v1.0 | Planning agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
