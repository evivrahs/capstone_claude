---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: architecture
status: Approved               # Draft | Approved
version: "1.0"
inputs:                        # approved documents this design is based on
  - "01-requirements/requirements.md v1.0"
prepared_by: Architecture agent (/architecture skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09        # YYYY-MM-DD
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 2
    used_for: "python scripts/tool_usage.py, f=docs/sdlc/SHOP-151/02-architecture/architecture.md"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "architect"
  - by: architect
    tool: Bash
    calls: 3
    used_for: "git status, ls tests, python scripts/trace_check.py"
  - by: architect
    tool: Read
    calls: 1
    used_for: "docs/sdlc/SHOP-151/01-requirements/requirements.md"
  - by: orchestrator
    tool: AskUserQuestion
    calls: 2
    used_for: "3 question(s), 1 question(s)"
  - by: orchestrator
    tool: SendMessage
    calls: 1
  - by: architect
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/02-architecture/architecture.md"
---

# Architecture: SHOP-151 — Add a delivery note to an order

## 1. Summary

A small Python package, `shop/`, built with the standard library only (Python 3.10+): a server-rendered HTML web app on `wsgiref`, backed by a local SQLite file through `sqlite3` (Q1, Q2). The package is layered so that the rules can be tested without a server. A pure note validator enforces BR-1 to BR-5 and BR-9. An order service enforces the editing window, ownership and the last-changed time (BR-6 to BR-8), using a single conditional `UPDATE` so the checks and the save are atomic. A view module escapes every dynamic value through one helper (FR-10, NFR-1). The customer is identified by a stand-in sign-in page that stores the customer ID in a cookie, read by one function that a later sign-in story replaces (Q3, A1). Pages for placing orders, the delivery sheet, the support view and a stand-in dispatch page that changes status complete the story (FR-2, FR-8, FR-9, FR-11). Nothing makes outbound network calls, and the server binds to `127.0.0.1`.

## 2. Context

- **No application code exists.** The repository holds only the SDLC pipeline. `shop/` does not exist yet; this story creates it (requirements section 10).
- **Language and tooling to follow**: Python 3.10.6 on this machine (`python --version`), standard library only (CLAUDE.md "Development"). Tests use `unittest` and are run with `python -m unittest discover tests` (CLAUDE.md); existing tests are plain `unittest.TestCase` classes using `tempfile` and `subprocess` (`tests/test_guard_agents.py`).
- **Patterns to reuse**: none for web, storage or domain code; the pipeline scripts (`scripts/sdlc_lib.py`, `scripts/read_story.py`) are command-line utilities. The design keeps the same conventions: standard library only, small modules, module docstrings, `unittest` tests.
- **Constraints from the pipeline**: the implementation phase may write only `docs/sdlc/SHOP-151/05-implementation/` and `shop/` (`extra_writable` in `.claude/sdlc-pipeline.json`). Code, tests, a `.gitignore` for the local database and a short README must therefore all live under `shop/`.
- **Environment**: Windows 11, project folder inside a OneDrive-synced directory (relevant to the SQLite file location, R-6).
- Files looked at: `CLAUDE.md`, `.claude/sdlc-pipeline.json`, `.claude/skills/architecture/template.md`, `tests/` (listing and `tests/test_guard_agents.py`), `scripts/` (listing), `docs/sdlc/SHOP-151/01-requirements/requirements.md`.

## 3. Architecture overview

```mermaid
flowchart LR
    Cust[Customer browser] -->|HTTP, cookie shop_customer| Web
    Drv[Driver / dispatch browser] --> Web
    Sup[Support browser] --> Web
    subgraph shop["shop/ (one local process, 127.0.0.1)"]
        Web["C-6 Web app (WSGI routes, forms)"]
        Id["C-5 Stand-in identity"]
        Views["C-7 HTML views (escaping)"]
        Svc["C-4 Order service"]
        Val["C-1 Note validation"]
        Model["C-2 Order model"]
        Store["C-3 Order store (SQLite)"]
        Web --> Id
        Web --> Svc
        Web --> Views
        Svc --> Val
        Svc --> Store
        Svc --> Model
        Store --> Model
        Views --> Model
    end
    Store --> DB[("SQLite file<br/>shop/var/shop.sqlite3")]
```

The web app (C-6) is a thin layer: it parses the request, asks the identity stand-in (C-5) who the customer is, calls the order service (C-4) and renders the result with the views (C-7). All rules live below the web layer: note validation (C-1) is a pure function, and the service (C-4) enforces status, ownership and timestamps against the store (C-3). Everything runs in one local process with no outbound calls (NFR-2).

## 4. Components

| ID | Component | New / changed | Responsibility | Location (module / path) |
| --- | --- | --- | --- | --- |
| C-1 | Note validation | New | Turn a raw note into a stored value (`str` or `None`) or reject it with the rule broken and a user message (BR-1 to BR-5, BR-9). Pure function, no I/O. | `shop/notes.py` |
| C-2 | Order model | New | The `Order` record and `OrderStatus` values with their display labels (FR-1). | `shop/models.py` |
| C-3 | Order store | New | Create the SQLite schema and read and write orders with parameterised SQL, including the conditional note update. | `shop/store.py` |
| C-4 | Order service | New | Use cases: place order, view own orders, update note, change status, delivery sheet, support view. Enforces BR-6, BR-7, BR-8 and maps failures to typed errors. Takes an injected clock. | `shop/service.py` |
| C-5 | Stand-in identity | New | Read and write the stand-in customer cookie and validate the customer ID format; the single place a real sign-in story replaces (A1). | `shop/identity.py` |
| C-6 | Web app | New | WSGI application: routing, form parsing (UTF-8, size limit), Post/Redirect/Get, error-to-HTTP-status mapping, security headers, request logging; `python -m shop` entry point. | `shop/web.py`, `shop/__main__.py` |
| C-7 | HTML views | New | Render every page as HTML, passing every dynamic value through one escaping helper (FR-10, NFR-1). | `shop/views.py` |

Tests live in `shop/tests/` (DD-10); `shop/README.md` explains how to run the app and tests; `shop/.gitignore` ignores `var/`.

## 5. Data model

One entity, `Order` (FR-1). SQLite table `orders`:

| Column | SQLite type | Constraint | Notes |
| --- | --- | --- | --- |
| `order_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Created at placement (A-6). |
| `customer_id` | TEXT | NOT NULL | Owning customer (A1, A-1). |
| `delivery_address` | TEXT | NOT NULL | Single free-text field (A7, A-2). |
| `status` | TEXT | NOT NULL, CHECK in (`placed`, `out_for_delivery`, `delivered`, `cancelled`) | `placed` at creation (A2). |
| `delivery_note` | TEXT | NULL, CHECK (`delivery_note IS NULL OR length(delivery_note) BETWEEN 1 AND 250`) | Stored exactly as validated, not escaped (BR-5, DD-7). SQLite `length()` on TEXT counts characters, matching BR-3 code points. |
| `delivery_note_updated_at` | TEXT | NULL | UTC ISO 8601, `YYYY-MM-DDTHH:MM:SS.ffffffZ` (A8, DD-9). NULL when no note was ever saved (BR-8). |
| `created_at` | TEXT | NOT NULL | UTC ISO 8601; used by AC-1 to check the note time equals placement time. |

Indexes: `idx_orders_status` on `status` (delivery sheet, NFR-4); `idx_orders_customer` on `customer_id` (customer's order list).

Python side (C-2), illustrative:

```python
class OrderStatus(str, Enum):          # str mixin: StrEnum needs 3.11
    PLACED = "placed"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    # .label -> "Placed", "Out for delivery", "Delivered", "Cancelled"

@dataclass(frozen=True)
class Order:
    order_id: int
    customer_id: str
    delivery_address: str
    status: OrderStatus
    delivery_note: str | None
    delivery_note_updated_at: datetime | None   # aware, UTC
    created_at: datetime
```

The database CHECK constraints are a backstop; C-1 and C-4 are where the rules are enforced (section 8).

Retention: kept as long as the order (requirements section 7); no separate retention or deletion in this story.

### Migrations

None for existing data: there is no existing data. C-3 creates the schema on start-up with `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` and sets `PRAGMA user_version = 1`, so a later story has a version number to migrate from.

## 6. Interfaces

Common to all HTML interfaces (IF-1 to IF-7): responses are `text/html; charset=utf-8` with the headers in DD-6. Forms are `application/x-www-form-urlencoded`, `method="post"`, `accept-charset="UTF-8"`; bodies larger than 16 KB get 413, bodies that are not valid UTF-8 get 400, and a field sent more than once gets 400. Successful POSTs redirect with 303 (Post/Redirect/Get). Note text is only ever sent in POST bodies, never in URLs (NFR-3).

### IF-1: `GET /signin`, `POST /signin`, `POST /signout` — stand-in sign-in (supports FR-4, FR-6; A1)

- **Caller / auth**: anyone. This is a stand-in, not authentication (R-1).
- **Request**: `POST /signin` field `customer_id`, trimmed, 1–64 characters of `A-Z a-z 0-9 _ -` (A-1).
- **Response**: 303 to `/orders`, setting cookie `shop_customer=<id>; Path=/; HttpOnly; SameSite=Lax`. `POST /signout` clears the cookie and redirects to `/signin`. `GET /signin` shows the form and the current customer, if any.
- **Errors**: 400 with the form re-shown and "Customer ID must be 1–64 letters, digits, '-' or '_'." when the format is wrong.

### IF-2: `GET /orders/new`, `POST /orders` — place an order (implements FR-2, FR-3, FR-7)

- **Caller / auth**: signed-in customer (C-5); no cookie → 303 to `/signin`.
- **Request**: `delivery_address` (required, A-2), `note` (optional, single-line `<input type="text">` with no `maxlength`, DD-8).
- **Response**: 303 to `/orders/{order_id}`.
- **Errors**: 400, form re-shown with the entered values (escaped) and the message from C-1 or the address check; no order is created (FR-3, AC-3).

### IF-3: `GET /orders`, `GET /orders/{order_id}` — customer view (implements FR-4, FR-10)

- **Caller / auth**: signed-in customer; the order's `customer_id` must equal the cookie's ID (BR-7).
- **Response**: `/orders` lists the customer's own orders (ID, status, note or "No note"). `/orders/{id}` shows ID, status, address, note or "No note", last-changed time, and, only when the status is Placed, the note form (pre-filled with the current note) with "Save note" and "Clear note" buttons. When not Placed the page says the note can no longer be changed because the order is `<status>`.
- **Errors**: 303 to `/signin` without a cookie; 404 "Order not found." for an unknown ID; 403 "You are not allowed to view or change this order." for another customer's order, with no order details in the page (FR-6 error row).

### IF-4: `POST /orders/{order_id}/note` — add, change or clear the note (implements FR-3, FR-4, FR-5, FR-6, FR-7)

- **Caller / auth**: signed-in customer who owns the order.
- **Request**: `note` field; an empty or whitespace-only value clears the note (BR-1). "Clear note" submits an empty value.
- **Response**: 303 to `/orders/{order_id}`.
- **Errors** (stored note and time unchanged in every case):
  - 400: validation failure (BR-3, BR-4), order page re-shown with the entered value and the message;
  - 403: not the owner (BR-7), no order details shown;
  - 404: order not found;
  - 409: order not Placed (BR-6), "The delivery note can no longer be changed because the order is Out for delivery." (status label inserted);
  - 303 to `/signin`: no cookie.

### IF-5: `GET /delivery-sheet` — delivery sheet (implements FR-8, FR-10)

- **Caller / auth**: driver / dispatch; no login in this story (A1).
- **Response**: a table of every order with status Out for delivery, ordered by `order_id`: order ID, delivery address, note or "No note". When there are none: "No orders out for delivery." Read-only: no forms.
- **Errors**: none specific (500 on unexpected failure, section 11).

### IF-6: `GET /support/orders/{order_id}` and `GET /support/orders` — support order view (implements FR-9, FR-10)

- **Caller / auth**: support agent; no login in this story (A1).
- **Response**: `/support/orders/{id}` shows order ID, status, address, note or "No note", and last-changed time (UTC, or "—" when none). `/support/orders` is a list linking to each order, plus a lookup-by-ID form using GET. No forms or links that change anything (BR-7, AC-10).
- **Errors**: 404 "Order not found."

### IF-7: `GET /dispatch`, `POST /dispatch/orders/{order_id}/status` — stand-in status change (implements FR-11)

- **Caller / auth**: whoever tests the app; no login (A1, stand-in for fulfilment).
- **Request**: `status`, one of `placed`, `out_for_delivery`, `delivered`, `cancelled`; any transition is allowed in the stand-in (A-3).
- **Response**: `/dispatch` lists all orders with ID, status and a status selector per order; POST redirects 303 to `/dispatch`.
- **Errors**: 400 unknown status; 404 order not found.

### IF-8: Order service Python API (C-4; used by C-6 and by tests)

Illustrative signatures:

```python
class OrderService:
    def __init__(self, store: OrderStore, clock: Callable[[], datetime]) -> None: ...
    def place_order(self, customer_id: str, delivery_address: str, note: str | None) -> Order: ...
    def list_customer_orders(self, customer_id: str) -> list[Order]: ...
    def get_customer_order(self, customer_id: str, order_id: int) -> Order: ...
    def update_note(self, customer_id: str, order_id: int, note: str | None) -> Order: ...
    def set_status(self, order_id: int, status: OrderStatus) -> Order: ...
    def delivery_sheet(self) -> list[Order]: ...
    def get_order(self, order_id: int) -> Order: ...          # support view
    def list_orders(self) -> list[Order]: ...                 # support list, dispatch

def normalise_note(raw: str | None) -> str | None: ...        # C-1, raises NoteValidationError
```

Errors (all subclass `ShopError`, each with a `rule` such as `"BR-3"` and a user `message`): `NoteValidationError` (BR-3, BR-4), `InvalidAddressError`, `OrderNotFound`, `NotOrderOwner` (BR-7), `NoteLocked` (BR-6, carries the status).

## 7. Key flows

### Place an order with an optional note (FR-2, FR-3, FR-7)

```mermaid
sequenceDiagram
    participant B as Customer browser
    participant W as C-6 Web app
    participant I as C-5 Identity
    participant S as C-4 Order service
    participant V as C-1 Note validation
    participant D as C-3 Order store
    B->>W: POST /orders (delivery_address, note)
    W->>I: current_customer(cookie)
    I-->>W: customer_id
    W->>S: place_order(customer_id, address, note)
    S->>V: normalise_note(note)
    alt invalid note (BR-3, BR-4)
        V-->>S: NoteValidationError(rule, message)
        S-->>W: error, nothing stored
        W-->>B: 400 form with message and entered values
    else valid (str or None)
        V-->>S: note
        S->>S: now = clock(); note_time = now if note else None
        S->>D: INSERT order (status placed, created_at = now)
        D-->>S: order_id
        S-->>W: Order
        W-->>B: 303 /orders/{id}
    end
```

Failure paths: no cookie → 303 to `/signin` before the service is called; empty address → 400 with the form re-shown; database error → 500 with a generic page, nothing committed (the INSERT runs in a transaction).

### Change or clear the note (FR-4, FR-5, FR-6, FR-7)

```mermaid
sequenceDiagram
    participant B as Customer browser
    participant W as C-6 Web app
    participant S as C-4 Order service
    participant V as C-1 Note validation
    participant D as C-3 Order store
    B->>W: POST /orders/{id}/note (note)
    W->>S: update_note(customer_id, id, note)
    S->>V: normalise_note(note)
    alt invalid
        V-->>S: NoteValidationError
        S-->>W: error
        W-->>B: 400, stored note unchanged
    else valid
        S->>D: UPDATE orders SET note=?, updated_at=? WHERE order_id=? AND customer_id=? AND status='placed'
        alt 1 row updated
            D-->>S: ok
            S-->>W: Order
            W-->>B: 303 /orders/{id}
        else 0 rows updated
            S->>D: SELECT order by id
            D-->>S: order or none
            S-->>W: OrderNotFound / NotOrderOwner / NoteLocked(status)
            W-->>B: 404 / 403 / 409, stored note unchanged
        end
    end
```

Validation runs before any database access, so a rejected note never touches the store. Ownership and the Placed check are part of the `UPDATE` itself (DD-5), so a status change that lands between reading the page and saving cannot let an edit through; the follow-up `SELECT` only decides which error to report.

### Delivery sheet and status change (FR-8, FR-11)

```mermaid
sequenceDiagram
    participant X as Dispatch browser
    participant W as C-6 Web app
    participant S as C-4 Order service
    participant D as C-3 Order store
    participant R as C-7 HTML views
    X->>W: POST /dispatch/orders/{id}/status (out_for_delivery)
    W->>S: set_status(id, OUT_FOR_DELIVERY)
    S->>D: UPDATE orders SET status=? WHERE order_id=?
    W-->>X: 303 /dispatch
    X->>W: GET /delivery-sheet
    W->>S: delivery_sheet()
    S->>D: SELECT ... WHERE status='out_for_delivery' ORDER BY order_id
    D-->>S: orders
    W->>R: render_delivery_sheet(orders)
    R-->>W: HTML, every value escaped, "No note" / "No orders out for delivery."
    W-->>X: 200 HTML
```

Failure paths: unknown status → 400; unknown order → 404; no matching orders → the empty-sheet message, status 200.

## 8. Business rules

| Rule | Enforced where | How |
| --- | --- | --- |
| BR-1 | C-1 (service layer) | `normalise_note`: `None`, `""` or whitespace-only after trimming returns `None`; C-3 stores NULL. Applies to placement and update. |
| BR-2 | C-1 | `raw.strip()` (Python's Unicode whitespace) before any other check; the trimmed value is what is checked and stored (see issue 1 in section 20 and A-8). |
| BR-3 | C-1; DB CHECK as backstop | `len(trimmed)` (Python `str` length = code points) > 250 → `NoteValidationError("BR-3", "The delivery note can be at most 250 characters (you entered N).")`. No truncation. No client-side `maxlength` (DD-8). |
| BR-4 | C-1 | Any character with `unicodedata.category(ch) == "Cc"` in the trimmed note → `NoteValidationError("BR-4", "The delivery note must be a single line of text without line breaks, tabs or other control characters.")`. |
| BR-5 | C-1 (allows), C-7 (escapes) | C-1 has no character blacklist besides Cc; the note is stored as entered after trimming. C-7 escapes on every output (DD-6, DD-7). SQL uses parameters only, so quotes are never interpreted by SQLite. |
| BR-6 | C-4 + C-3 | Conditional `UPDATE ... AND status='placed'` (DD-5); a 0-row result with an existing, owned order raises `NoteLocked(status)`. C-7 also hides the note form when not Placed, but the server check is authoritative. |
| BR-7 | C-5 + C-4 + C-3 | C-5 supplies the customer ID; the `UPDATE` also matches `customer_id`; a 0-row result on another customer's order raises `NotOrderOwner`. Support (IF-6), delivery sheet (IF-5) and dispatch (IF-7) have no note-changing route at all. |
| BR-8 | C-4 | `place_order` sets `delivery_note_updated_at = now` only when the normalised note is not `None`; `update_note` sets it on every successful save, including clearing (to `now`, with note NULL) and re-saving the same text (A-4). Rejections raise before the store is written. |
| BR-9 | C-1, C-3, C-6, C-7 | No translation or Unicode normalisation; UTF-8 end to end (form decoding, SQLite TEXT, `charset=utf-8` responses and `<meta charset="utf-8">`). |

## 9. Security and privacy

- **Authentication and authorisation**: none real in this story (A1). Customer routes (IF-2 to IF-4) require the stand-in cookie and enforce ownership in the service (BR-7). The delivery sheet, support view and dispatch page are open, as the requirements allow (A1). Every stand-in is behind a single function or route group so the later sign-in story can replace or protect it. The server binds to `127.0.0.1` by default (A-5) so the open pages are not reachable from the network (R-1, R-2).
- **Cookie**: `HttpOnly`, `SameSite=Lax`, `Path=/`; the value is validated against the A-1 format on every request, and an invalid cookie is treated as signed out. `SameSite=Lax` also stops cross-site form posts from carrying the cookie (basic CSRF mitigation, R-1).
- **Output escaping (FR-10, NFR-1)**: C-7 builds HTML from fixed templates in which every dynamic value goes through `esc(value) = html.escape(str(value), quote=True)`; values only appear in element text or double-quoted attribute values, never in `<script>`, `style`, URLs or unquoted attributes. Defence in depth: `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'` (no scripts at all), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.
- **Injection**: all SQL is parameterised (`?` placeholders); no string-built SQL. Status values are checked against `OrderStatus` before reaching SQL.
- **Input validation**: C-1 for notes, C-5 for customer IDs, C-6 for body size (16 KB), UTF-8 decoding, duplicate fields and integer order IDs in paths (non-integer → 404).
- **Personal data**: notes and addresses can hold personal details. They are never logged (NFR-3, DD-11) and are not put in URLs. The SQLite file is local and git-ignored (`shop/.gitignore`).
- **Secrets**: none.
- **Audit logging**: none beyond the last-changed time (Q7); full history is out of scope.
- **Compliance scope**: no payment data. Personal data stays on the local machine.

## 10. Non-functional requirements

| NFR | Target | How the design meets it |
| --- | --- | --- |
| NFR-1 | The four test inputs appear as literal text on the delivery sheet, support view and customer view | Single escaping helper in C-7 used for every dynamic value, values only in text or quoted attributes, plus CSP that forbids all scripts (DD-6). Tests render all three views with each input and assert the escaped form is present and the raw markup is absent. |
| NFR-2 | 0 outbound network calls | Standard library only, no HTTP client modules imported in `shop/`. Tests patch `socket.socket.connect` and `socket.create_connection` to fail while running the full in-process flow, and a static test checks `shop/` imports none of `urllib.request`, `http.client`, `smtplib`, `ftplib`. |
| NFR-3 | 0 occurrences of note text in logs | C-6 logs only method, path template, status code, duration and, for rejections, the rule ID (DD-11). Notes travel only in POST bodies, so the `wsgiref` request line never contains them. A test captures all `shop` logger output and stderr during a full run and asserts no test note text appears. |
| NFR-4 | Note save < 200 ms; 500-order sheet < 1 s on a developer machine | Pure validation, one indexed single-row `UPDATE`, one indexed `SELECT` on `status`, string-built HTML. A test seeds 500 Out-for-delivery orders in a temporary SQLite file and times `update_note` and a `GET /delivery-sheet` through the WSGI app. |
| NFR-5 | `Côté jardin`, `門の横`, `🚪 side door` round-trip identical | UTF-8 throughout, no normalisation, length counted on Python `str` (code points). Round-trip test through IF-4 and all three views. |
| NFR-6 | Every BR-1 to BR-9 has a unit test, incl. 250/251 | `shop/tests/test_notes.py` and `test_service.py` have at least one test named per rule (`test_br3_250_accepted`, `test_br3_251_rejected`, …). Test command: DD-10 (see issue 2, section 20). |
| NFR-7 | Each rejection message names the rule and, for length, the limit and length entered | Fixed message catalogue in C-1 and C-4 (section 8 and IF-4); tests assert the exact messages, including "250" and the entered length. |

## 11. Error handling

| Situation (from the requirements) | Detected by | Handling and what the user sees | Related |
| --- | --- | --- | --- |
| Note longer than 250 characters after trimming | C-1 | `NoteValidationError(BR-3)`; 400, form re-shown with "The delivery note can be at most 250 characters (you entered N)." and the entered text. Nothing saved; at placement no order is created. | FR-3, IF-2, IF-4 |
| Note contains a control character | C-1 | `NoteValidationError(BR-4)`; 400 with the single-line message. Nothing saved. | FR-3, IF-2, IF-4 |
| Note change when Out for delivery, Delivered or Cancelled | C-4 (0-row conditional UPDATE, then lookup) | `NoteLocked`; 409 page "The delivery note can no longer be changed because the order is <status>." Note and time unchanged. | FR-5, IF-4 |
| Note change by a customer who doesn't own the order | C-4 | `NotOrderOwner`; 403 "You are not allowed to view or change this order." without any order details. | FR-6, IF-3, IF-4 |
| Note change for an order ID that doesn't exist | C-4 / C-6 (non-integer ID) | `OrderNotFound`; 404 "Order not found." | FR-4, IF-3, IF-4, IF-6, IF-7 |
| No orders out for delivery | C-7 | 200, "No orders out for delivery." | FR-8, IF-5 |
| Not signed in on a customer route (stand-in) | C-5 | 303 to `/signin`. | A1, IF-2 to IF-4 |
| Unexpected error (e.g. database locked) | C-6 top-level handler | 500 generic page "Something went wrong. Please try again."; the exception type and traceback are logged without request bodies (DD-11). SQLite writes are single statements in a transaction, so nothing is half-saved. Retrying a note save is idempotent (same text, new time). | All |

Idempotency: placing an order is not idempotent (a double submit creates two orders); acceptable for the stand-in because Post/Redirect/Get prevents resubmission on refresh. Note saves are idempotent in content.

## 12. Observability

- Standard `logging`, logger `shop`, configured in `shop/__main__.py` to stderr at INFO.
- One line per request: method, matched route template (for example `POST /orders/{id}/note`), status code, duration in ms. No query strings, bodies, notes, addresses or cookie values.
- Rejections: rule ID and route, e.g. `note rejected rule=BR-3 route=POST /orders/{id}/note`; the order ID may be logged, the note text never.
- Errors: exception type and traceback at ERROR (tracebacks contain no request bodies because the web layer never puts them in exception messages; tests in NFR-3 check this).
- No metrics or alerts: local stand-in with no monitoring stack (NFR-2).

## 13. Design decisions

| ID | Decision | Options considered | Why | Source |
| --- | --- | --- | --- | --- |
| DD-1 | Standard-library web app: WSGI app served by `wsgiref.simple_server`, server-rendered HTML, no framework. | Stdlib web app; Flask; library + CLI only | No new dependencies, matches the repository's stdlib-only rule, gives real HTML views to test escaping (NFR-1). | Q1 |
| DD-2 | SQLite through `sqlite3`, one local file (default `shop/var/shop.sqlite3`, overridable with `--db` / `SHOP_DB_PATH`); tests use a temporary file or `:memory:`. | SQLite file; in-memory dict; JSON file | Persists across restarts, parameterised queries, indexes for NFR-4, no external service (NFR-2). | Q2 |
| DD-3 | Stand-in sign-in page stores the customer ID in an `HttpOnly`, `SameSite=Lax` cookie, read by `identity.current_customer(environ)`. | Cookie via sign-in page; form/query field; HTTP header | Behaves like a session in the browser, keeps IDs out of URLs, one function to replace later. | Q3, A1 |
| DD-4 | Layering: pure validator (C-1) → service (C-4) → store (C-3); thin web (C-6) and views (C-7). Rules never in the web layer. | Layered; all logic in request handlers | Rules are unit-testable without a server (NFR-6); stand-ins can be swapped later. | NFR-6, codebase (small single-purpose modules) |
| DD-5 | Note update is one conditional `UPDATE ... WHERE order_id=? AND customer_id=? AND status='placed'`; a follow-up read only picks the error. | Conditional update; read-check-then-write | Atomic: no window between the status/owner check and the save (FR-5, FR-6). | FR-5, FR-6 |
| DD-6 | Escape on output with one helper (`html.escape(..., quote=True)`) in C-7, values only in text or quoted attributes, plus a no-script CSP and `nosniff`. | Escape on output; escape on input; template engine | Escaping is context-dependent and belongs at output (BR-5); CSP adds a second layer at no cost. | FR-10, NFR-1, BR-5 |
| DD-7 | Store the note raw (trimmed, not escaped). | Raw; HTML-escaped in DB | BR-5 requires storing exactly as entered; avoids double escaping and keeps the data usable for non-HTML outputs later. | BR-5 |
| DD-8 | Server is the only length authority; no HTML `maxlength` on the note input. | No maxlength; `maxlength="250"` | Browsers count `maxlength` in UTF-16 units, so a valid 250-code-point note with emoji would be blocked (conflicts with BR-3/A5, NFR-5). | BR-3, A5, NFR-5 |
| DD-9 | Injected clock (`Callable[[], datetime]`, default UTC now); times stored as UTC ISO 8601 with microseconds and `Z`, shown in UTC. One `now` per operation, so at placement `delivery_note_updated_at == created_at`. | Injected clock; direct `datetime.now` | Makes AC-1 and AC-6 deterministic; microseconds make "time updated" observable. | FR-7, A8, AC-1 |
| DD-10 | Tests in `shop/tests/` (with `__init__.py`), run with `python -m unittest discover -s shop/tests -t .`; web tests call the WSGI app in process (no sockets). | `shop/tests`; top-level `tests/` | The implementation phase may only write `shop/`; in-process WSGI tests are fast and need no ports. | Pipeline config (`extra_writable`), NFR-6 |
| DD-11 | Log request metadata and rule IDs only; never bodies, notes, addresses or cookies. | Metadata only; debug logging of forms | NFR-3 and privacy (A9). | NFR-3, A9 |
| DD-12 | Stand-in status change is a `/dispatch` page allowing any status transition. | Open dispatch page; CLI script; test-only function | Lets the editing window and delivery sheet be tested by hand and by tests (FR-11) with the same app; transition rules belong to the real fulfilment story. | FR-11, A-3 |
| DD-13 | HTTP mapping: 400 validation, 403 not owner, 404 not found, 409 not Placed, 413 body too large, 303 after successful POST. | Dedicated codes; 200 with error text | Distinct codes make tests precise and follow HTTP semantics; PRG prevents duplicate posts on refresh. | Section 8 of requirements |

## 14. Testing approach

All tests use `unittest`, a temporary SQLite database and a fixed, steppable clock; web-level tests build WSGI `environ` dictionaries (with `wsgiref.util.setup_testing_defaults`) and call the app directly. No test doubles for external systems are needed (there are none).

| AC | Test level | How it will be verified |
| --- | --- | --- |
| AC-1 | Integration (WSGI) + unit (service) | Sign in as `cust-a`, POST `/orders` with address "12 High St" and note "Side gate is open"; assert 303, then the stored order has status Placed, customer `cust-a`, the note, and `delivery_note_updated_at == created_at == clock time`. |
| AC-2 | Unit (service) | `place_order` with `None`, `""` and `"   "`; each order has note `None` and `delivery_note_updated_at` `None`. |
| AC-3 | Unit (C-1) + integration | 250-code-point note (including multi-byte characters) accepted unchanged at placement and update; 251 rejected with "at most 250 characters (you entered 251)"; at placement the order count is unchanged; on update the stored note is unchanged. |
| AC-4 | Unit (C-1, service) | Save `"  Leave with number 12  "`; stored note is `"Leave with number 12"`. |
| AC-5 | Unit (C-1) + integration | Order with "Side gate"; save `"Side\ngate"` and `"Side\tgate"` (internal); 400 with the allowed-characters message; stored note still "Side gate". |
| AC-6 | Integration (WSGI) | GET `/orders/{id}` shows "Side gate is open"; POST change to "Leave with number 12" → stored and time advanced; POST empty → note `None` and time advanced again. |
| AC-7 | Integration (WSGI) | For each of Out for delivery, Delivered, Cancelled (set via IF-7): change and clear attempts → 409 with the status in the message; note and time unchanged; the customer page has no note form. |
| AC-8 | Integration (WSGI) | Order of `cust-a`; signed in as `cust-b`, POST note → 403, page does not contain the note; note and time unchanged. GET by `cust-b` → 403 without the note. |
| AC-9 | Integration (WSGI) | Orders 1 (Out for delivery, note), 2 (Out for delivery, none), 3 (Placed, "Ring twice"); GET `/delivery-sheet` lists 1 and 2 with IDs and addresses, "Side gate is open", "No note", and not "Ring twice"; with none out for delivery the page contains "No orders out for delivery." |
| AC-10 | Integration (WSGI) | GET `/support/orders/{id}` shows ID, status, address, "Leave with number 12" and the formatted time; the HTML contains no `<form method="post"` and no link to a note-changing route. |
| AC-11 | Integration (WSGI) | Save `<script>alert(1)</script> & "gate"`; stored value identical; customer view, support view and (after status change) delivery sheet contain `&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;gate&quot;` and not the raw `<script>`; CSP header present. Same loop for the four NFR-1 inputs. |
| AC-12 | Integration (WSGI) | Save "門の横 🚪 Côté jardin" (and the NFR-5 strings); stored value identical; each view contains the text unchanged; response decodes as UTF-8. |

NFR tests (NFR-2, NFR-3, NFR-4, NFR-6) are described in section 10. A manual smoke test (run `python -m shop`, place an order in a browser, switch customers, dispatch, view the sheet) is left to the verify phase.

## 15. Rollout

- New, self-contained package; nothing existing changes. No feature flag: there is no deployed system.
- Run locally with `python -m shop [--host 127.0.0.1] [--port 8000] [--db PATH]`; the schema is created on first start.
- Backward compatibility: none needed. `PRAGMA user_version = 1` marks the schema for later migrations.
- Rollback: revert the commits; delete the local database file.

## 16. Work outline

| ID | Work item | Delivers | Depends on |
| --- | --- | --- | --- |
| T-1 | Package skeleton (`shop/__init__.py`, `shop/tests/__init__.py`, `.gitignore`), order model and statuses, SQLite store with schema, indexes and parameterised queries including the conditional note update. | C-2, C-3, FR-1 | — |
| T-2 | Note validation with the rule IDs and message catalogue, and its unit tests (BR-1 to BR-5, BR-9, 250/251 boundary). | C-1, FR-3, NFR-5, NFR-6, NFR-7 | — |
| T-3 | Order service with injected clock and typed errors: place order, list/get own orders, update note, set status, delivery sheet, support queries; unit tests for BR-6, BR-7, BR-8. | C-4, IF-8, FR-2, FR-4, FR-5, FR-6, FR-7, FR-11 | T-1, T-2 |
| T-4 | HTML views with the escaping helper: sign-in, new order, customer list and order page, delivery sheet, support list and view, dispatch, error pages. | C-7, FR-8, FR-9, FR-10, NFR-1 | T-1 |
| T-5 | Stand-in identity and WSGI app: routing, form parsing and limits, PRG, error mapping, security headers, request logging, `python -m shop` entry point. | C-5, C-6, IF-1 to IF-7, NFR-2, NFR-3 | T-3, T-4 |
| T-6 | In-process web tests for AC-1 to AC-12 and the NFR-1 to NFR-5 tests (escaping inputs, no network, no note text in logs, timing, round-trip). | AC-1 to AC-12, NFR-1 to NFR-5 | T-5 |
| T-7 | `shop/README.md`: how to run the app and the tests, and which parts are stand-ins. | NFR-6 (test command), DD-10 | T-5 |

## 17. Risks

| ID | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| R-1 | The stand-ins have no real authentication: anyone who can reach the app can sign in as any customer, change statuses or read notes; there is no CSRF token. | Notes (personal data) exposed if the app were reachable by others. | Accepted by the requirements (A1). Bind to `127.0.0.1` (A-5), `SameSite=Lax` cookie, `form-action 'self'` CSP; README states it is not for deployment; real sign-in is a separate story. |
| R-2 | The stand-ins are later mistaken for production code. | Insecure code reaches a real deployment. | Stand-ins isolated in C-5 and the `/dispatch` routes, marked in docstrings and README. |
| R-3 | `shop/tests` is not found by the project's documented command `python -m unittest discover tests`. | Tests may be skipped by someone running only the standard command; NFR-6 wording (issue 2). | Documented command in DD-10 and `shop/README.md`; suggest a later `chore/` change to CLAUDE.md or a loader in `tests/` (outside this story's writable paths). |
| R-4 | Format characters (Unicode Cf, e.g. right-to-left override or zero-width characters) are allowed because BR-4 covers Cc only. | A note could display misleadingly on the delivery sheet (text-direction tricks). | Matches the approved rule; escaping still prevents markup. Listed for a future story if it matters. |
| R-5 | Double-submitting the place-order form creates two orders. | Duplicate stand-in orders. | PRG avoids refresh resubmits; acceptable for the stand-in; real checkout will handle idempotency. |
| R-6 | The project folder is synced by OneDrive, which can lock or sync the SQLite file mid-write. | "database is locked" errors or a conflicted copy during manual testing. | Tests use temporary files outside the repository or `:memory:`; the DB path is configurable (`--db`, `SHOP_DB_PATH`); README suggests a path outside OneDrive; the 500 handler covers locking errors. |

## 18. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A-1 | Stand-in customer IDs are 1–64 characters of letters, digits, `-` and `_`. | Keeps the cookie value safe and simple; no format is defined in the requirements. |
| A-2 | The stand-in delivery address is required, trimmed, at most 200 characters and free of control characters; it is escaped like the note. | Minimal stand-in (A7); enough to stop empty orders and oversized input. Real address validation is out of scope. |
| A-3 | The stand-in status change allows any transition between the four statuses. | FR-11 is a test stand-in for fulfilment; transition rules belong to the real fulfilment story. |
| A-4 | Saving the same note text again counts as a successful save and updates the last-changed time. | BR-8 says "every successful save". |
| A-5 | The app runs as one local, single-threaded process bound to `127.0.0.1` by default. | Local stand-in (NFR-2); single-threaded `wsgiref` avoids SQLite write contention. |
| A-6 | Order IDs are SQLite integer keys. | Simplest unique identifier; ownership checks make ID guessing harmless for customer routes. |
| A-7 | Times are shown in UTC with the "UTC" label. | A8 stores UTC; no user time zone exists in the stand-in. |
| A-8 | Trimming (BR-2) removes all leading and trailing Unicode whitespace, including line breaks and tabs, before BR-4 is checked, so only control characters inside the note are rejected. | Literal order of BR-2 then BR-4; see issue 1 in section 20. |

## 19. Open questions

None.

## 20. Issues found in the requirements

| Requirement | Issue | Effect on the design |
| --- | --- | --- |
| BR-2, BR-4 (AC-5) | Ambiguous: BR-2 trims whitespace before checking, and Python/Unicode whitespace includes line breaks and tabs. Read literally, a note with only a trailing line break is trimmed and accepted, while BR-4 and A6 suggest any line break is rejected. AC-5 does not say where the break is. | Designed to the literal order (A-8): trim first, then reject control characters left inside the note. AC-5 is tested with internal line breaks and tabs. If line breaks at the ends must also be rejected, only C-1 changes (trim spaces only, or check Cc before trimming). |
| NFR-6 | "Tests run with the project's standard test command": the documented command is `python -m unittest discover tests`, but the implementation phase may only write `shop/`, so `shop/` tests can't be picked up by that command without a change outside the story's writable paths. | Tests use `python -m unittest discover -s shop/tests -t .` (DD-10), documented in `shop/README.md`; R-3. The user may accept this as the standard command for `shop/` or plan a `chore/` change. |

## 21. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | How should `shop/` be built: standard-library web app, Flask web app, or library + CLI with no web? | Stdlib web app | User → DD-1 |
| Q2 | Where should orders be stored: SQLite file, in memory only, or a JSON file? | SQLite file | User → DD-2 |
| Q3 | How should the stand-in customer ID reach the app: sign-in cookie, form/query field, or HTTP header? | Stand-in sign-in cookie | User → DD-3 |

## 22. Traceability

| Requirement | Components | Interfaces | Decisions | Tasks | Tests (AC) |
| --- | --- | --- | --- | --- | --- |
| FR-1 | C-2, C-3 | IF-8 | DD-2, DD-9 | T-1 | AC-1 |
| FR-2 | C-4, C-6, C-7 | IF-2, IF-8 | DD-1, DD-4, DD-13 | T-3, T-5 | AC-1, AC-2 |
| FR-3 | C-1, C-4 | IF-2, IF-4, IF-8 | DD-4, DD-8 | T-2, T-3 | AC-3, AC-4, AC-5, AC-11, AC-12 |
| FR-4 | C-4, C-5, C-6, C-7 | IF-1, IF-3, IF-4, IF-8 | DD-3, DD-5 | T-3, T-4, T-5 | AC-6, AC-12 |
| FR-5 | C-3, C-4 | IF-4, IF-8 | DD-5, DD-13 | T-1, T-3 | AC-7 |
| FR-6 | C-3, C-4, C-5 | IF-1, IF-3, IF-4 | DD-3, DD-5 | T-3, T-5 | AC-8 |
| FR-7 | C-3, C-4 | IF-2, IF-4, IF-8 | DD-9 | T-1, T-3 | AC-1, AC-2, AC-6 |
| FR-8 | C-4, C-7 | IF-5 | DD-6 | T-3, T-4, T-5 | AC-9 |
| FR-9 | C-4, C-7 | IF-6 | DD-6 | T-3, T-4, T-5 | AC-10 |
| FR-10 | C-7 | IF-3, IF-5, IF-6 | DD-6, DD-7 | T-4, T-6 | AC-11 |
| FR-11 | C-4, C-6, C-7 | IF-7, IF-8 | DD-12 | T-3, T-5 | AC-7, AC-9 |
| NFR-1 | C-6, C-7 | IF-3, IF-5, IF-6 | DD-6 | T-4, T-6 | AC-11 |
| NFR-2 | All | — | DD-1, DD-2 | T-5, T-6 | Section 10 (no-network test) |
| NFR-3 | C-6 | All | DD-11 | T-5, T-6 | Section 10 (log capture test) |
| NFR-4 | C-3, C-4, C-7 | IF-4, IF-5 | DD-2, DD-5 | T-1, T-6 | Section 10 (timing test) |
| NFR-5 | C-1, C-3, C-6, C-7 | IF-4, IF-3, IF-5, IF-6 | DD-8 | T-2, T-6 | AC-12 |
| NFR-6 | C-1, C-4 | — | DD-4, DD-10 | T-2, T-3, T-7 | AC-3 (boundary); per-BR unit tests |
| NFR-7 | C-1, C-4, C-7 | IF-2, IF-4 | DD-13 | T-2, T-3 | AC-3, AC-5, AC-7 |

## 23. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Initial draft from requirements v1.0 and answers Q1–Q3 | Architecture agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
