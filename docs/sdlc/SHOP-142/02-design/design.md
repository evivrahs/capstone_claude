---
story_id: SHOP-142
title: "Save payment cards for faster checkout"
phase: design
status: Approved               # Draft | Approved
version: "1.0"
inputs:                        # approved documents this design is based on
  - "01-requirements/requirements.md v1.1"
prepared_by: Design agent (/design skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09
open_questions: 2
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: PowerShell
    calls: 1
    used_for: "python scripts/tool_usage.py"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "designer"
  - by: designer
    tool: Bash
    calls: 4
    used_for: "git status, git ls-files, cat .claude/sdlc-pipeline.json, grep -n"
  - by: designer
    tool: Read
    calls: 2
    used_for: "docs/sdlc/SHOP-142/01-requirements/requirements.md, .claude/skills/design/template.md"
  - by: orchestrator
    tool: AskUserQuestion
    calls: 3
    used_for: "4 question(s), 3 question(s), 1 question(s)"
  - by: orchestrator
    tool: ToolSearch
    calls: 1
  - by: orchestrator
    tool: SendMessage
    calls: 2
  - by: designer
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-142/02-design/design.md"
  - by: orchestrator
    tool: Bash
    calls: 1
    used_for: "git status"
---

# Design: SHOP-142 — Save payment cards for faster checkout

## 1. Summary

SHOP-142 is built as a new, self-contained shop service in a new top-level `shop/` folder in
this repository (Q1). It uses Python, FastAPI, SQLAlchemy 2, Alembic and PostgreSQL, with
server-rendered Jinja pages and Stripe.js (Q2). The shop functions the story depends on
(sign-in, checkout and orders, audit log, analytics) are provided as minimal host services
behind interfaces, so a real shop's services can replace them later (Q3). New cards are entered
in Stripe's embedded Payment Element and paid with PaymentIntents using
`setup_future_usage=on_session` (Q4). The shop keeps its own `saved_card` record, which is the
source for every list (Q6). The record is written synchronously when the order is finalised,
and a Stripe webhook repeats the same idempotent save as a backup (Q5). Card details never
reach the shop's servers: the shop stores only Stripe IDs, brand, last 4 digits, expiry,
fingerprint, the default flag and consent.

## 2. Context

**There is no application code in this repository to build on.** The repository holds only the
SDLC pipeline: Python 3.10+ standard-library scripts and hooks, skills and agent definitions,
and `unittest` tests for the pipeline. There is no shop, checkout, account system, database or
Stripe client. Requirements OQ-3 asked which application this would be built on. The user chose
a new app in this repository (Q1), its stack (Q2) and minimal host services (Q3).

What the design follows from the repository:

- Python 3.10+ as the language floor (same as the pipeline tooling).
- Tests are automated and run from the command line. The pipeline uses
  `python -m unittest discover tests`. The shop uses pytest in `shop/tests/`, which the
  pipeline's discovery (limited to `tests/`) does not pick up.
- The rule "standard library only" applies to the pipeline's scripts and hooks, not to the shop
  app. The shop declares its own dependencies in `shop/pyproject.toml`.

Files looked at: `CLAUDE.md`, `README.md`, `.claude/sdlc-pipeline.json`, `.gitignore`, the
list of tracked files (`git ls-files`), `docs/sdlc/SHOP-142/01-requirements/requirements.md`
(v1.1, Approved) and `.claude/skills/design/template.md`.

Planned layout of the new app:

```
shop/
├── pyproject.toml            # FastAPI, SQLAlchemy 2, Alembic, psycopg 3, stripe, Jinja2, pytest, playwright
├── docker-compose.yml        # PostgreSQL 16 for local runs and tests
├── migrations/               # Alembic
├── app/
│   ├── main.py, config.py, db.py
│   ├── observability/        # logging (PAN redaction), metrics
│   ├── host/                 # minimal host services: auth, accounts, cart/orders, audit, analytics
│   ├── payments/             # gateway interface, Stripe gateway, fake gateway, webhooks
│   ├── saved_cards/          # models, repository, rules, service, purge, API
│   ├── checkout/             # payment API, finalise, pages
│   ├── account/              # Payment methods page
│   ├── templates/            # Jinja templates
│   └── static/js/            # checkout.js, payment_methods.js
└── tests/                    # unit/, integration/, e2e/
```

## 3. Architecture overview

```mermaid
flowchart LR
    B[Desktop browser<br/>Jinja pages + Stripe.js] -->|HTTPS, session cookie| API[FastAPI app]
    B -->|card fields in iframe, 3-D Secure| SJS[Stripe.js / Payment Element]
    SJS --> STRIPE[(Stripe)]

    subgraph API[FastAPI app - shop/app]
        CO[C-4 Checkout payment API + pages]
        PM[C-5 Payment methods API + page]
        WH[C-6 Stripe webhook handler]
        SVC[C-1 Saved card service]
        REPO[C-2 Saved card repository]
        GW[C-3 Payment gateway]
        PURGE[C-11 Purge and reconcile jobs]
        AUTH[C-7 Auth / session]
        ORD[C-8 Orders]
        AUD[C-9 Audit log]
        ANA[C-10 Analytics]
    end

    CO --> AUTH
    PM --> AUTH
    CO --> ORD
    CO --> SVC
    PM --> SVC
    WH --> SVC
    WH --> ORD
    PURGE --> SVC
    SVC --> REPO
    SVC --> GW
    SVC --> AUD
    SVC --> ANA
    CO --> ANA
    CO --> GW
    GW -->|stripe-python, server-side secret key| STRIPE
    STRIPE -->|signed webhooks| WH
    REPO --> DB[(PostgreSQL)]
    ORD --> DB
    AUD --> DB
    ANA --> DB
```

The browser never sends card data to the shop: card fields live in Stripe's iframe, and
3-D Secure runs in Stripe.js. The shop's server talks to Stripe only through the payment gateway
(C-3), using Stripe IDs. The saved card service (C-1) owns every rule about saved cards (limit,
default, duplicates, expiry, consent). The checkout (C-4), the Payment methods page (C-5), the
webhook handler (C-6) and the purge jobs (C-11) all go through it. The host services (C-7 to C-10)
are minimal and sit behind interfaces (IF-12).

## 4. Components

| ID | Component | New / changed | Responsibility | Location (module / path) |
| --- | --- | --- | --- | --- |
| C-1 | Saved card service | New | All saved-card rules and operations: save (with duplicate check, limit, default, consent), list (with expiry), delete, set default, apply expiry updates, purge | `shop/app/saved_cards/service.py`, `rules.py` |
| C-2 | Saved card repository and models | New | SQLAlchemy models and queries for `stripe_customer_link` and `saved_card`; every query is scoped by customer ID | `shop/app/saved_cards/models.py`, `repository.py` |
| C-3 | Payment gateway | New | `PaymentGateway` interface over Stripe (customers, PaymentIntents, payment methods, webhook signature check); `StripeGateway` (stripe-python) and `FakeGateway` (tests) | `shop/app/payments/gateway.py`, `stripe_gateway.py`, `fake_gateway.py` |
| C-4 | Checkout payment API and pages | New | Payment step page, PaymentIntent create/update, order finalisation (with the save step), confirmation page | `shop/app/checkout/api.py`, `service.py`, `pages.py`, `templates/checkout/*`, `static/js/checkout.js` |
| C-5 | Payment methods API and page | New | Account page and JSON API to list, delete and set the default card | `shop/app/saved_cards/api.py`, `shop/app/account/pages.py`, `templates/account/payment_methods.html`, `static/js/payment_methods.js` |
| C-6 | Stripe webhook handler | New | Verifies signatures and processes events idempotently: `payment_intent.succeeded` (backup save and order completion), `payment_method.updated` / `payment_method.automatically_updated` (expiry), `payment_method.detached` (remove stale record) | `shop/app/payments/webhooks.py` |
| C-7 | Auth / session (host) | New (minimal) | Signed session cookie, CSRF token, `current_customer` dependency (signed-in or guest); a test sign-in for development and tests | `shop/app/host/auth.py` |
| C-8 | Accounts, cart and orders (host) | New (minimal) | Minimal customer accounts (with deletion), a cart with a server-calculated total, and orders linked to a PaymentIntent | `shop/app/host/accounts.py`, `orders.py` |
| C-9 | Audit log (host) | New (minimal) | Writes audit events in the caller's DB transaction | `shop/app/host/audit.py` |
| C-10 | Analytics (host) | New (minimal) | Emits analytics events to an `analytics_event` table and a structured log line; a failure never blocks the caller | `shop/app/host/analytics.py` |
| C-11 | Purge and reconcile jobs | New | Removes cards from Stripe and the shop when an account is deleted (NFR-7); hourly sweeper retries pending purges and detaches orphaned Stripe payment methods | `shop/app/saved_cards/purge.py`, run by `python -m app.jobs.sweep` |
| C-12 | Configuration and app wiring | New | Settings from environment (Stripe keys, webhook secret, DB URL, session secret, `SAVED_CARDS_ENABLED`, `CONSENT_TEXT_VERSION`), dependency wiring | `shop/app/config.py`, `main.py`, `db.py` |
| C-13 | Logging and metrics | New | Structured JSON logs with request IDs, a redaction filter that masks any 13–19 digit sequence, Prometheus metrics at `/metrics` | `shop/app/observability/` |

## 5. Data model

```mermaid
erDiagram
    CUSTOMER ||--o| STRIPE_CUSTOMER_LINK : "has at most one"
    CUSTOMER ||--o{ SAVED_CARD : "owns 0..5"
    CUSTOMER ||--o{ ORDERS : "places"
    CUSTOMER {
        uuid id PK
        text email UK
        timestamptz created_at
        timestamptz deleted_at "null unless deleted"
    }
    STRIPE_CUSTOMER_LINK {
        uuid customer_id PK,FK
        text stripe_customer_id UK
        timestamptz created_at
        timestamptz purge_requested_at "set on account deletion"
    }
    SAVED_CARD {
        uuid id PK
        uuid customer_id FK
        text stripe_payment_method_id UK
        text brand
        char4 last4
        smallint exp_month
        smallint exp_year
        text fingerprint
        boolean is_default
        timestamptz consent_at
        text consent_text_version
        timestamptz created_at
        timestamptz updated_at
    }
    ORDERS {
        uuid id PK
        uuid customer_id FK "null for guests"
        text payment_intent_id UK
        integer amount_minor
        char3 currency
        text status "pending | paid | failed"
        text payment_method_kind "new_card | saved_card"
        uuid saved_card_id "card used, if any"
        boolean save_card_requested
        timestamptz consent_at
        text consent_text_version
        text card_save_outcome "not_requested | saved | updated_existing | limit_reached | failed"
        timestamptz created_at
        timestamptz completed_at
    }
    AUDIT_EVENT {
        bigint id PK
        timestamptz occurred_at
        uuid account_id
        text actor "customer | system"
        text action "card_saved | card_deleted | default_changed"
        text payment_method_id
        jsonb details "no card data"
    }
    ANALYTICS_EVENT {
        bigint id PK
        timestamptz occurred_at
        text name
        boolean signed_in
        uuid customer_id "null for guests"
        jsonb properties
    }
    PROCESSED_WEBHOOK_EVENT {
        text stripe_event_id PK
        text type
        timestamptz processed_at
    }
```

**`saved_card`** (the story's own table; fields are exactly the ones in requirements section 7):

- `id` UUID primary key. This is the ID exposed in the API and pages; Stripe IDs are never sent
  to the browser for saved cards (DD-17).
- `customer_id` UUID, not null, foreign key to `customer.id`, `ON DELETE CASCADE`.
- `stripe_payment_method_id` text, not null, unique.
- `brand` text (Stripe's `card.brand`, e.g. `visa`), `last4` char(4) with check `last4 ~ '^[0-9]{4}$'`,
  `exp_month` smallint with check 1–12, `exp_year` smallint with check 2000–2100,
  `fingerprint` text, not null.
- `is_default` boolean, not null, default false.
- `consent_at` timestamptz, not null; `consent_text_version` text, not null (FR-2).
- `created_at`, `updated_at` timestamptz, not null.
- Constraints and indexes:
  - `UNIQUE (customer_id, fingerprint)`: BR-6, so there are no duplicates (FR-10).
  - Partial unique index `ON saved_card (customer_id) WHERE is_default`: at most one default (BR-4).
  - Index `(customer_id, created_at DESC)`: listing and choosing the "most recently saved" card (FR-8, NFR-4).
- The 5-card limit (BR-1) is checked in C-1 while holding a lock on the customer's
  `stripe_customer_link` row (DD-10). A count can't be expressed as a plain constraint.
- Retention: a row lives until the card is deleted, the account is deleted (purged within 24
  hours, NFR-7), or Stripe reports the payment method as detached.

**`stripe_customer_link`**: one Stripe customer per shop account (A4 of the requirements).
Kept separate from the host's `customer` table so that a real shop's account model can replace
the host. `purge_requested_at` marks accounts that are waiting for Stripe removal.

**`orders`** (host, minimal): holds what the save step needs so that it can be done or repeated
idempotently from either finalisation or the webhook: `save_card_requested`, `consent_at`,
`consent_text_version` and the result `card_save_outcome`. The total is calculated on the server
from the cart.

**`audit_event`**, **`analytics_event`** (host, minimal) and **`processed_webhook_event`**
(webhook idempotency). Retention for audit and analytics events isn't specified (OQ-2).

No table has a column for a card number or CVV, and none is ever written (BR-7, NFR-1).

### Migrations

All new tables, one Alembic revision per area, applied in this order:

1. `0001_host`: `customer`, `orders`, `audit_event`, `analytics_event`.
2. `0002_saved_cards`: `stripe_customer_link`, `saved_card` with their constraints and indexes.
3. `0003_webhooks`: `processed_webhook_event`.

There is no existing data: no cards are saved today and the database is new.
Downgrades drop the tables in reverse order.

## 6. Interfaces

Common to every HTTP interface:

- **Auth**: a signed, `HttpOnly`, `Secure`, `SameSite=Lax` session cookie (C-7). Requests that
  change state (`POST`, `PATCH`, `PUT`, `DELETE`) need the `X-CSRF-Token` header that matches
  the session.
- **Errors**: JSON `{"error": {"code": "<code>", "message": "<text safe for the user>"}}`.
- `/api/me/*` and the account pages need a signed-in customer (401 otherwise, or a redirect to
  sign-in for pages). Any saved card ID that doesn't belong to the signed-in customer returns
  **404 `not_found`**, the same as a card that doesn't exist (NFR-2, AC-16).
- When `SAVED_CARDS_ENABLED` is false, the save option and saved cards aren't shown, and
  `/api/me/payment-methods*` returns 404 (DD-16).

### IF-1: GET /checkout/payment — payment step page (implements FR-1, FR-3, FR-9, FR-13)

- **Caller / auth**: browser; guest or signed-in customer.
- **Request**: the session's cart.
- **Response**: an HTML page with:
  - for signed-in customers, a radio group (`fieldset` + `legend`) listing saved cards
    (brand, last 4, `MM/YY`, a "Default" label, an "Expired" label). The default is preselected.
    Expired cards are shown but disabled (FR-3, FR-11).
  - a "Use a new card" option containing the Stripe Payment Element mount point.
  - for signed-in customers only, the unticked tick box "Save this card for future purchases"
    with the consent text and its version (FR-1, BR-2). When the customer has 5 saved cards
    (expired ones included), the box is disabled and described by the message "You've saved
    the maximum of 5 cards. To save this card, remove one on the Payment methods page first."
    with a link (FR-9).
  - guests: no tick box and no saved cards (FR-13).
  - if saved cards can't be loaded, the new-card form and "Saved cards are unavailable right
    now", with no save box (A-3).
- **Side effects**: emits the analytics event `checkout_started` (FR-14).
- **Errors**: redirects to the cart if it is empty.

### IF-2: POST /api/checkout/payment-intents — start payment (implements FR-1, FR-4)

- **Caller / auth**: `checkout.js`; guest or signed-in customer; CSRF.
- **Request**: `{}` (the amount and currency come from the session's cart, never from the client).
- **Response**: `201 {"payment_intent_id": "pi_…", "client_secret": "…", "save_allowed": bool, "save_blocked_reason": null | "limit_reached"}`.
  Creates the PaymentIntent with `payment_method_types=["card"]` and a pending order. Reuses the
  pending order's PaymentIntent if one already exists for this cart.
- **Errors**: `409 cart_empty`; `502 payment_provider_unavailable`.

### IF-3: PATCH /api/checkout/payment-intents/{payment_intent_id} — choose how to pay (implements FR-1, FR-2, FR-4, FR-9, FR-13)

- **Caller / auth**: `checkout.js`, just before confirming; CSRF. The PaymentIntent must belong
  to the session's pending order (otherwise 404).
- **Request**:
  - `{"method": "new_card", "save_card": bool, "consent_text_version": "…"}`, or
  - `{"method": "saved_card", "saved_card_id": "<uuid>"}`.
- **Behaviour**:
  - `new_card` with `save_card: true` (signed-in only): checks the limit (BR-1). Makes sure there
    is a Stripe customer (creates one if needed, DD-13). Updates the PaymentIntent with
    `customer` and `setup_future_usage=on_session` (DD-6). Records `save_card_requested`,
    `consent_at = now()` and the version on the order (FR-2, A-2).
  - `new_card` with `save_card: false`: clears `setup_future_usage` and the save fields.
  - `saved_card`: loads the card scoped to the customer and rejects expired cards. Updates the
    PaymentIntent with `customer` and `payment_method`.
- **Response**: `200 {"client_secret": "…"}`.
- **Errors**: `401 sign_in_required` (a guest sent `save_card: true` or `saved_card`);
  `404 not_found` (card or PaymentIntent not the customer's); `409 card_expired`;
  `409 card_limit_reached`; `422 consent_version_mismatch` (the version isn't the current one);
  `502 payment_provider_unavailable`.

After a `200`, the browser confirms with Stripe.js: `stripe.confirmPayment({elements, …})` for a
new card, or `stripe.confirmCardPayment(client_secret)` for a saved card. No card number or CVV
is requested for a saved card. Stripe shows 3-D Secure when the issuer requires it (FR-4, NFR-3).
The `return_url` is IF-4's page route for redirect-based authentication.

### IF-4: POST /api/checkout/orders/finalise — complete the order (implements FR-1, FR-2, FR-7, FR-9, FR-10, FR-12, FR-14)

- **Caller / auth**: `checkout.js` after Stripe confirms, or the `return_url` handler
  `GET /checkout/return?payment_intent=…`; CSRF for the POST. The PaymentIntent must belong to
  the session's order.
- **Request**: `{"payment_intent_id": "pi_…"}`.
- **Behaviour**: calls `CheckoutService.complete_order(payment_intent_id)`, which the webhook also
  uses. It locks the order row. If the order is already completed, it returns the stored result
  (idempotent). Otherwise it retrieves the PaymentIntent from Stripe:
  - `succeeded`: marks the order paid. If `save_card_requested`, calls
    `SavedCardService.save_from_payment(...)` and stores `card_save_outcome`. Emits
    `checkout_completed`, `payment_method_used` and (on success) `card_saved`.
  - `requires_payment_method` / `canceled` (declined, or 3-D Secure failed or cancelled):
    the order stays pending; no card is saved (AC-3, AC-6).
- **Response**: `200 {"order_id": "<uuid>", "status": "paid", "card_save_outcome": "…", "redirect": "/checkout/confirmation/<order_id>"}`
  or `402 {"error": {"code": "payment_failed", "message": "…"}}` with the decline or
  3-D Secure message from Stripe, mapped to safe text.
- **Errors**: `404 not_found`; `402 payment_failed`; `502 payment_provider_unavailable` (the
  client can retry; the webhook also completes the order).

### IF-5: GET /checkout/confirmation/{order_id} — confirmation page (implements FR-12)

- **Caller / auth**: the session that placed the order (404 otherwise).
- **Response**: order confirmation. When `card_save_outcome` is `failed` or `limit_reached`, it
  shows "We couldn't save your card. You can save it at your next checkout." (FR-12), in an
  `aria-live="polite"` region.

### IF-6: GET /api/me/payment-methods — list saved cards (implements FR-3, FR-5, FR-11)

- **Caller / auth**: signed-in customer.
- **Response**: `200 {"cards": [{"id", "brand", "last4", "exp_month", "exp_year", "is_default", "is_expired"}], "count": n, "limit": 5}`,
  newest first. Read from the shop's database only (DD-8).
- **Errors**: `401 sign_in_required`; `503 saved_cards_unavailable`.

### IF-7: GET /account/payment-methods — Payment methods page (implements FR-5, FR-6, FR-7, FR-11)

- **Caller / auth**: signed-in customer (otherwise a redirect to sign-in).
- **Response**: an HTML list of the cards as in IF-6. Each card has a "Delete" button, which
  opens a native `<dialog>` confirmation, and a "Make default" button, which is shown only on
  non-default, non-expired cards. Results are announced in an `aria-live` region. If there are
  no cards, a message says that cards can be saved at checkout (adding a card here is out of
  scope).

### IF-8: DELETE /api/me/payment-methods/{saved_card_id} — delete a card (implements FR-6, FR-8)

- **Caller / auth**: signed-in customer; CSRF; card must be the customer's own.
- **Behaviour**: `SavedCardService.delete(customer_id, saved_card_id)` (see the delete flow in section 7).
- **Response**: `200 {"cards": [...]}` (the updated list, including any new default).
- **Errors**: `401`; `404 not_found`; `502 payment_provider_unavailable`, with the message
  "We couldn't delete this card. Please try again." The card stays listed.

### IF-9: PUT /api/me/payment-methods/default — set the default card (implements FR-7)

- **Caller / auth**: signed-in customer; CSRF.
- **Request**: `{"saved_card_id": "<uuid>"}`.
- **Response**: `200 {"cards": [...]}`.
- **Errors**: `401`; `404 not_found`; `409 card_expired` (BR-4).

### IF-10: POST /webhooks/stripe — Stripe events (implements FR-11, FR-12 backup, FR-6 consistency)

- **Caller / auth**: Stripe. There is no session or CSRF; the `Stripe-Signature` header is
  verified against `STRIPE_WEBHOOK_SECRET` using the raw body (400 if invalid).
- **Events handled**:
  - `payment_intent.succeeded` → `CheckoutService.complete_order(pi_id)` (same idempotent path as IF-4).
  - `payment_intent.payment_failed` → marks the order failed if it is still pending (no save).
  - `payment_method.updated`, `payment_method.automatically_updated` → `SavedCardService.apply_card_update(pm)`.
    Updates `exp_month`/`exp_year` (and brand or last 4 if the card was reissued), which makes an
    expired card usable again (FR-11).
  - `payment_method.detached` → deletes the matching `saved_card` row if one still exists
    (a detach done outside the shop).
- **Idempotency**: the event ID is inserted into `processed_webhook_event` in the same
  transaction as the handling. A duplicate event returns 200 without doing anything.
- **Response**: `200` when handled or ignored; `500` on a transient failure, so Stripe retries.

### IF-11: Account-deleted hook and sweeper job (implements NFR-7)

- `SavedCardService.request_purge(customer_id)` is called by the host's account deletion
  (C-8 `AccountService.delete_account`). It sets `purge_requested_at` and tries the purge at
  once: `customers.delete` in Stripe (which removes its payment methods), then deletes the
  `saved_card` and `stripe_customer_link` rows.
- `python -m app.jobs.sweep` runs hourly (cron or a scheduler in the deployment). It retries
  pending purges, and it detaches Stripe payment methods attached to a shop customer that have
  no `saved_card` row and belong to an order whose save failed (orphans from DD-19).

### IF-12: Host service interfaces (Q3)

Python `Protocol`s, so that a real shop's services can replace the minimal ones:

```python
class AuthProvider(Protocol):
    def current_customer(self, request: Request) -> CustomerRef | None: ...   # None = guest
class OrderService(Protocol):
    def create_pending(self, cart: Cart, customer: CustomerRef | None) -> Order: ...
    def lock_by_payment_intent(self, session: Session, pi_id: str) -> Order | None: ...
    def mark_paid(self, session: Session, order: Order) -> None: ...
class AuditLog(Protocol):
    def record(self, session: Session, *, account_id: UUID, actor: str, action: str,
               payment_method_id: str, details: dict) -> None: ...
class AnalyticsSink(Protocol):
    def emit(self, name: str, *, signed_in: bool, customer_id: UUID | None, **props) -> None: ...
```

### IF-13: Payment gateway (Stripe API calls) (implements FR-1, FR-4, FR-6, FR-10, FR-11)

```python
class PaymentGateway(Protocol):
    def create_customer(self, *, shop_customer_id: UUID, idempotency_key: str) -> str: ...
    def create_payment_intent(self, *, amount_minor: int, currency: str, order_id: UUID) -> PaymentIntentInfo: ...
    def update_payment_intent(self, pi_id: str, *, customer: str | None, payment_method: str | None,
                              setup_future_usage: Literal["on_session"] | None) -> PaymentIntentInfo: ...
    def retrieve_payment_intent(self, pi_id: str) -> PaymentIntentInfo: ...   # status, customer, payment_method
    def retrieve_card(self, pm_id: str) -> CardInfo: ...   # brand, last4, exp_month, exp_year, fingerprint, customer
    def detach_payment_method(self, pm_id: str) -> None: ...   # "resource_missing" counts as success
    def delete_customer(self, stripe_customer_id: str) -> None: ...
    def parse_webhook(self, payload: bytes, signature: str) -> WebhookEvent: ...
```

`StripeGateway` uses stripe-python with a pinned API version, `max_network_retries=2`, a
10-second timeout and idempotency keys on every create. It raises `PaymentProviderUnavailable`
on network errors, 5xx responses and timeouts, and `PaymentDeclined` for card errors. Only IDs and
the card's display fields are returned; the SDK's own logging is set to `WARNING`.

## 7. Key flows

### Save a new card at checkout (FR-1, FR-2, FR-7, FR-9, FR-10, FR-12)

```mermaid
sequenceDiagram
    participant U as Customer (browser)
    participant JS as checkout.js + Stripe.js
    participant CO as C-4 Checkout
    participant SC as C-1 Saved card service
    participant GW as C-3 Gateway
    participant S as Stripe
    participant DB as PostgreSQL

    U->>CO: GET /checkout/payment (IF-1)
    CO->>SC: list_for_checkout(customer)
    SC->>DB: select saved cards
    CO-->>U: page: saved cards, unticked save box (enabled if under 5)
    JS->>CO: POST /api/checkout/payment-intents (IF-2)
    CO->>GW: create PaymentIntent (cart total, card only)
    CO-->>JS: client_secret
    U->>JS: types card into Payment Element, ticks "Save this card"
    JS->>CO: PATCH payment-intent {new_card, save_card: true, consent version} (IF-3)
    CO->>SC: check limit (BR-1), ensure Stripe customer
    SC->>GW: create customer (first time only, idempotency key)
    CO->>GW: update PI: customer, setup_future_usage=on_session
    CO->>DB: order.save_card_requested, consent_at, consent_text_version
    JS->>S: confirmPayment (card data goes to Stripe only)
    S-->>JS: succeeded (after 3-D Secure if required)
    JS->>CO: POST /api/checkout/orders/finalise (IF-4)
    CO->>DB: lock order, not yet completed
    CO->>GW: retrieve PI -> succeeded, payment_method pm_new
    CO->>DB: mark order paid
    CO->>SC: save_from_payment(order, pm_new)
    SC->>GW: retrieve card(pm_new): brand, last4, expiry, fingerprint
    SC->>DB: lock stripe_customer_link row
    alt fingerprint already saved (BR-6)
        SC->>DB: update existing row: new pm id, expiry, consent
        SC->>GW: detach old pm
    else new card and under 5
        SC->>DB: insert saved_card (default if first card, FR-7)
    end
    SC->>DB: audit card_saved (same transaction)
    CO-->>JS: {order_id, card_save_outcome}
    JS->>U: confirmation page (IF-5)
```

Failure paths:

- **Declined, or 3-D Secure failed or cancelled** (AC-3, AC-6): Stripe.js returns an error, or the
  PaymentIntent is not `succeeded`. The order stays pending and nothing is saved. The customer
  stays on the payment step with the message and can retry or choose another card. Stripe
  detaches nothing because the card wasn't attached.
- **Save fails after a successful payment** (FR-12, AC-13): `save_from_payment` raises (Stripe
  unavailable when retrieving the card, a DB error, or the limit was reached in another tab).
  The order is already paid in its own committed transaction. The outcome is set to `failed` or
  `limit_reached`, the new payment method is detached (best effort, DD-19), and the confirmation
  page shows the "couldn't save" message.
- **Browser closes before finalise**: the `payment_intent.succeeded` webhook runs the same
  `complete_order`, so the order is completed and the card saved (Q5).

### Pay with a saved card (FR-3, FR-4, NFR-3)

```mermaid
sequenceDiagram
    participant U as Customer (browser)
    participant JS as checkout.js + Stripe.js
    participant CO as C-4 Checkout
    participant GW as C-3 Gateway
    participant S as Stripe

    U->>JS: default card preselected; places order
    JS->>CO: PATCH payment-intent {saved_card, saved_card_id} (IF-3)
    CO->>CO: card belongs to customer and is not expired
    CO->>GW: update PI: customer, payment_method=pm
    CO-->>JS: client_secret
    JS->>S: confirmCardPayment(client_secret) (no card number, no CVV)
    alt issuer requires 3-D Secure
        S-->>U: 3-D Secure challenge (Stripe modal)
        U->>S: completes challenge
    end
    S-->>JS: succeeded
    JS->>CO: POST finalise (IF-4) -> order paid, payment_method_used=saved_card
    CO-->>U: confirmation
```

Failure paths: a decline, or a 3-D Secure failure or cancellation, returns the customer to the
payment step with the message. They can choose another saved card or a new card (IF-3 can be
called again on the same PaymentIntent). No order is placed.

### Delete a card (FR-6, FR-8)

```mermaid
sequenceDiagram
    participant U as Customer (browser)
    participant PM as C-5 Payment methods
    participant SC as C-1 Saved card service
    participant GW as C-3 Gateway
    participant DB as PostgreSQL

    U->>PM: Delete -> confirmation dialog -> Confirm
    PM->>SC: delete(customer_id, card_id) (IF-8)
    SC->>DB: lock stripe_customer_link; load card WHERE id and customer_id (404 if none)
    SC->>GW: detach payment method (resource_missing = already gone)
    SC->>DB: delete saved_card
    opt deleted card was the default
        SC->>DB: set default = most recently saved non-expired remaining card (FR-8)
        SC->>DB: audit default_changed (actor system)
    end
    SC->>DB: audit card_deleted; commit
    SC-->>PM: updated list
    PM-->>U: list updated, focus moved, result announced
```

Failure paths: if Stripe is unavailable, the detach raises and the transaction is rolled back,
so the card stays listed and an error is shown with a retry (requirements error table). If the
customer cancels the dialog, no request is sent (AC-8).

### Card expiry updated by Stripe (FR-11)

```mermaid
sequenceDiagram
    participant S as Stripe
    participant WH as C-6 Webhook handler
    participant SC as C-1 Saved card service
    participant DB as PostgreSQL

    S->>WH: payment_method.automatically_updated (signed)
    WH->>WH: verify signature; event not processed yet
    WH->>SC: apply_card_update(pm)
    SC->>DB: update exp_month, exp_year (and brand, last4 if changed)
    opt customer has no default and the card is now valid
        SC->>DB: make it the default (A-4)
    end
    WH->>DB: insert processed_webhook_event; commit
    WH-->>S: 200
```

Failure paths: an invalid signature returns 400 and is logged. A DB error returns 500, and
Stripe retries for up to 3 days. An unknown payment method (not saved) is acknowledged with
200 and ignored.

## 8. Business rules

| Rule | Enforced where | How |
| --- | --- | --- |
| BR-1 (max 5 cards, expired included) | Client and API (C-4 IF-1/IF-3), service (C-1) | IF-1 disables the box at 5 cards. IF-3 rejects `save_card` with `409 card_limit_reached`. `save_from_payment` counts again under the per-customer row lock (DD-10), so two tabs can't go over 5. At the limit the outcome is `limit_reached` and the payment still completes. |
| BR-2 (unticked opt-in) | Client and API | The box is rendered unticked. A card is saved only if the order has `save_card_requested = true`, which is set only by an explicit `save_card: true` in IF-3. `setup_future_usage` is set only in that case. |
| BR-3 (signed-in only) | API (C-7 dependency) and templates | `/api/me/*` and the account page need a signed-in customer. IF-3 returns 401 for a guest asking to save or use a saved card. The templates don't render the save box or saved cards for guests. |
| BR-4 (one default; an expired card can't be default) | Database and service | A partial unique index on `(customer_id) WHERE is_default`. IF-9 rejects expired cards with `409`. Default changes happen under the per-customer lock. An expired default is replaced when cards are listed (DD-12). |
| BR-5 (expired after the last day of the expiry month) | Service (`rules.is_expired`) | `is_expired(exp_month, exp_year, today) = (exp_year, exp_month) < (today.year, today.month)`, with `today` in UTC (A-1). Computed when read and never stored, so a card becomes expired with no job. |
| BR-6 (same fingerprint = same card) | Database and service | `UNIQUE (customer_id, fingerprint)`. `save_from_payment` looks the fingerprint up first and updates the existing row (DD-11). |
| BR-7 (no full card number or CVV received, stored or logged) | Architecture, logging, tests | Card fields are only in Stripe's iframe (DD-5). No model, request schema or table has a card number or CVV field. The C-13 log filter masks any 13–19 digit sequence. A pre-release scan checks logs and the DB dump (NFR-1). |

## 9. Security and privacy

- **Authentication and authorisation per interface**:
  - IF-1, IF-2, IF-4 and IF-5 are open to guests and signed-in customers. A guest's order is
    bound to their session.
  - IF-3, IF-4 and IF-5 check that the PaymentIntent or order belongs to the session's order.
  - IF-6 to IF-9 need a signed-in customer. Every query is
    `WHERE id = :id AND customer_id = :current_customer`, and a miss returns 404 (NFR-2).
  - IF-10 is authenticated by the Stripe signature only.
  - IF-11 and the sweeper are internal and not exposed over HTTP.
- **CSRF**: a token in the session, sent as a header on every state-changing request, plus
  `SameSite=Lax` cookies.
- **Payment data**: card number, CVV and 3-D Secure data stay in Stripe's iframe and Stripe.js.
  The shop handles only `pi_…`, `pm_…` and `cus_…` IDs and the display fields. This keeps the
  shop in PCI DSS SAQ A scope (NFR-1). The checkout page's Content-Security-Policy allows
  scripts and frames only from `self` and `https://js.stripe.com` (plus Stripe's 3-D Secure
  frame hosts) and sets `frame-ancestors 'none'`.
- **The amount is set on the server**, from the cart, never by the client.
- **Personal data**: the shop stores brand, last 4, expiry, fingerprint, consent time and consent
  text version, which are not card data under PCI. Consent is recorded (FR-2). On account
  deletion the Stripe customer is deleted and the rows removed within 24 hours (NFR-7, IF-11).
- **Secrets**: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` and `SESSION_SECRET` come from
  environment variables (C-12). They are never committed or logged. `.env` is git-ignored. Only
  the publishable key reaches the browser.
- **Input validation**: Pydantic models for every request body. IDs are validated as UUIDs or
  as Stripe ID prefixes. Unknown fields are rejected.
- **Audit logging** (NFR-8): `card_saved`, `card_deleted` and `default_changed` are written by C-9
  in the same DB transaction as the change, with account ID, payment method ID, actor and
  timestamp. `details` holds only non-card data (e.g. `{"reason": "default_deleted"}`).
- **Compliance scope**: PCI DSS SAQ A, GDPR consent and erasure, and SCA through 3-D Secure.

## 10. Non-functional requirements

| NFR | Target | How the design meets it |
| --- | --- | --- |
| NFR-1 | SAQ A eligible; zero card numbers in logs and DB scans before release | Payment Element iframe only (DD-5). There are no card-number fields anywhere. A redaction log filter (C-13). Request bodies are not logged. A release check (`shop/tools/pan_scan.py`, T-14) scans the logs and a DB dump for Luhn-valid 13–19 digit numbers and must find zero. |
| NFR-2 | Others' cards → "not found"; every saved-card endpoint has authorisation tests | Queries scoped by customer, with 404 on a miss (section 9). Integration tests call every IF-3, IF-6, IF-8 and IF-9 path as a guest and as another customer (AC-16). |
| NFR-3 | All Stripe 3-D Secure test cards pass | Confirmation through Stripe.js handles `requires_action`. The `return_url` handles redirects. An end-to-end suite in Stripe test mode runs the 3-D Secure test cards, including "always authenticate", "authenticate unless set up", and a failed challenge (DD-9). |
| NFR-4 | p95 server response under 500 ms for listing | Lists come only from PostgreSQL (DD-8), with no Stripe call on the read path. Index `(customer_id, created_at DESC)`. At most 5 rows. The `saved_cards_list_duration_seconds` histogram has an alert at p95 > 400 ms. A load test in T-14 checks p95 at a target of 50 requests per second. |
| NFR-5 | WCAG 2.2 AA | Native HTML controls: a radio group in a `fieldset` with a `legend`; a checkbox with a `<label>`, and its disabled state described by `aria-describedby`; a `<dialog>` for delete confirmation with focus kept inside it and returned afterwards; `aria-live` for results and errors. Text and labels are in the shop's HTML (not only in images), with focus outlines and 24×24 px minimum targets (WCAG 2.5.8). The Stripe Payment Element has its own accessibility. Checked with axe-core in Playwright plus a manual keyboard and screen-reader checklist. |
| NFR-6 | Latest 2 versions of Chrome, Edge, Firefox, Safari | Plain HTML, CSS and ES2020 JavaScript with no build step. Playwright end-to-end tests run on Chromium, Chrome, Edge (`msedge` channel), Firefox and WebKit. A manual smoke test runs on real Safari (R-8). |
| NFR-7 | Removal within 24 hours of account deletion | Immediate purge on the account-deleted hook, with an hourly sweeper retry (IF-11). The `saved_card_purge_pending_oldest_seconds` gauge has an alert above 12 hours. Deleting a card removes it from Stripe first (IF-8). |
| NFR-8 | 100% of save, delete and default-change events in the audit log | Audit rows are written in the same transaction as the change, so a change can't be committed without its audit row. Tests check one row per action, including system default changes (FR-8, DD-12). |

## 11. Error handling

| Situation (from the requirements) | Detected by | Handling and what the user sees | Related |
| --- | --- | --- | --- |
| Payment succeeds but saving the card fails | C-1 `save_from_payment` raises, or the limit is reached under the lock | The order is marked paid in a committed transaction before the save. The save runs in its own transaction. On failure: `card_save_outcome = failed` or `limit_reached`, the new payment method is detached (best effort; the sweeper retries), the `card_save_failed` metric and log fire, and the confirmation page says "We couldn't save your card. You can save it at your next checkout." Not retried later, because the customer was told it wasn't saved. | FR-12, IF-4, IF-5, DD-19 |
| Payment with a saved card is declined | Stripe.js `confirmCardPayment` error; PaymentIntent status in IF-4 | The usual decline message (Stripe's `decline_code` mapped to safe text). The customer can choose another saved card or a new card on the same PaymentIntent. No order is placed. | FR-4, IF-3, IF-4 |
| 3-D Secure fails or is cancelled | Stripe.js error (`payment_intent_authentication_failure`); PaymentIntent back to `requires_payment_method` | No payment is taken. The customer returns to the payment step with "Your bank couldn't confirm this payment. Try again or use another card." | FR-4, NFR-3 |
| Saved cards can't be loaded | C-1 list raises (DB error or timeout; 2-second statement timeout) | IF-1 renders the new-card form with "Saved cards are unavailable right now", with no save box (A-3). The customer can still pay. IF-6 returns 503. | FR-3, IF-1, IF-6 |
| Deleting a card fails | Gateway raises `PaymentProviderUnavailable`, or a DB error | The transaction is rolled back and the card stays listed. "We couldn't delete this card. Please try again." is announced, and the dialog closes with focus on the card's Delete button. Retrying is safe because a missing payment method counts as already detached. | FR-6, IF-8 |
| Customer already has 5 saved cards | C-1 count in IF-1 and IF-3 | The box is disabled with the explanation and a link to Payment methods. The payment proceeds. | FR-9, IF-1, IF-3 |
| Stripe unavailable when starting or updating payment | Gateway raises | `502 payment_provider_unavailable`. The page shows "Payment is unavailable right now, please try again." (existing behaviour for any card payment). | IF-2, IF-3 |
| Finalise call lost or repeated | Order row lock and completed state | `complete_order` is idempotent per PaymentIntent. A repeat returns the stored result. The webhook completes the order if the browser never calls finalise. | IF-4, IF-10 |
| Webhook delivered twice or out of order | `processed_webhook_event` | Duplicates are ignored. Expiry updates take the values from the event's payment method object, so applying them twice gives the same result. | IF-10 |

Retries: Stripe calls use stripe-python's automatic retries (2) with idempotency keys on creates
(`cust-<shop_customer_id>`, `pi-<order_id>`). User-facing actions are not retried automatically
beyond that.

## 12. Observability

- **Logs** (structured JSON, request ID, customer ID, Stripe object IDs; never card data or request
  bodies from payment endpoints): save outcome per order, deletes, default changes, webhook
  events (type, ID, result), Stripe errors (type, code, request ID), purge attempts.
- **Metrics** (Prometheus, `/metrics`, internal only):
  - `saved_card_save_total{outcome}` (saved, updated_existing, limit_reached, failed)
  - `saved_card_delete_total{outcome}`, `saved_card_default_change_total{actor}`
  - `saved_cards_list_duration_seconds` (histogram, label `page`)
  - `stripe_request_duration_seconds{operation}`, `stripe_errors_total{operation,type}`
  - `stripe_webhook_events_total{type,result}`
  - `saved_card_purge_pending_oldest_seconds` (gauge)
  - `checkout_payment_total{method,result}` (saved_card / new_card)
- **Alerts**: save failure rate above 5% over 15 minutes; any webhook signature failures in
  5 minutes; webhook handler error rate above 1%; list p95 above 400 ms for 10 minutes;
  `saved_card_purge_pending_oldest_seconds` above 12 hours (NFR-7); Stripe error rate above 5%.
- **Analytics** (FR-14, C-10): `checkout_started`, `checkout_completed` (property
  `payment_method_kind`), `payment_method_used` (`saved_card` | `new_card`), `card_saved`
  (property `duplicate`), and `card_deleted`. Each event has `signed_in`, a timestamp and
  `customer_id` (null for guests). Events are emitted after the business transaction commits, and
  a failure is logged but never blocks the customer.

## 13. Design decisions

| ID | Decision | Options considered | Why | Source |
| --- | --- | --- | --- | --- |
| DD-1 | Build a new self-contained shop app in `shop/` in this repository | New app here; an existing app added later; a stack-neutral design only | The pipeline's implementation and testing phases can build and run it here | Q1 |
| DD-2 | Python 3.10+, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, PostgreSQL 16, pytest | TypeScript Node and React; Java Spring Boot | Matches the repository's Python tooling with the smallest new toolchain. PostgreSQL gives row locks and partial unique indexes for BR-1 and BR-4 | Q2 |
| DD-3 | Server-rendered Jinja pages with small vanilla JavaScript modules and Stripe.js, no front-end build | React SPA; HTMX | Fewer moving parts for 3 screens. Native HTML controls help NFR-5 and NFR-6 | Q2 (stack option chosen), codebase has no front end |
| DD-4 | Minimal host services (auth, accounts, cart/orders, audit, analytics) behind `Protocol` interfaces | Test doubles only; a full basic shop | A runnable, testable checkout without growing the scope. Replaceable when a real shop exists | Q3 |
| DD-5 | Stripe Payment Element (cards only) with PaymentIntents | Stripe Checkout hosted page | Keeps SAQ A while the shop controls the save box, consent version, limit message and accessibility | Q4 |
| DD-6 | Save with `setup_future_usage=on_session`, attaching to the Stripe customer only when the box is ticked | `off_session`; a separate SetupIntent after payment | Charging without the customer present is out of scope. One authorisation saves the card only if the payment succeeds (FR-1). Saved-card payments still get 3-D Secure when required | FR-1, FR-4, scope |
| DD-7 | Write the saved-card record synchronously in order finalisation. The `payment_intent.succeeded` webhook runs the same idempotent `complete_order` as a backup | Synchronous only; webhook only | The confirmation page knows the result straight away (FR-12), and nothing is lost if the browser drops off | Q5 |
| DD-8 | The shop's `saved_card` table is the source for every list, kept in sync by webhooks | Call the Stripe API on every list | Meets NFR-4 with no Stripe call on the read path. The default flag and consent need a local table anyway | Q6 |
| DD-9 | `PaymentGateway` interface with a `FakeGateway` for unit and integration tests, plus an end-to-end suite in Stripe test mode that is skipped when the test keys are missing | Mocks only | Fast offline tests, while NFR-3, real 3-D Secure and fingerprints are still verified | Q7 |
| DD-10 | Serialise each customer's card changes with `SELECT … FOR UPDATE` on their `stripe_customer_link` row | Advisory locks; serializable isolation; no lock | Simple and correct for the 5-card count and the default switch under concurrent tabs | BR-1, BR-4 |
| DD-11 | On a duplicate fingerprint, keep the existing `saved_card` row, point it at the new payment method, update expiry (and consent), then detach the old payment method | Keep the old payment method and detach the new one | The new payment method carries the current expiry details in Stripe, so later payments use them. There is still one entry for the customer (FR-10, AC-11) | FR-10, BR-6 |
| DD-12 | Expiry is computed when read (UTC). If the default card has expired, the list operation replaces it with the most recently saved non-expired card using the FR-8 rule, and audits this as a system `default_changed` | A daily job; leave an expired default flagged | Meets BR-4 without a scheduler, using the same rule as FR-8. The requirements don't specify this case (see section 20) | BR-4, BR-5, FR-8 |
| DD-13 | Create the Stripe customer when a customer first asks to save a card (IF-3), with an idempotency key, and reuse it afterwards | Create it after the payment succeeds | `setup_future_usage` needs a customer on the PaymentIntent before confirmation (see section 20) | A4, FR-1 |
| DD-14 | Delete detaches from Stripe first, then deletes the row in the same transaction. A missing payment method in Stripe counts as success | Delete the row first and detach in the background | The card stays listed if Stripe fails, as the error table requires, and a retry is safe | FR-6, A5 |
| DD-15 | The consent text and its version are configuration (`CONSENT_TEXT_VERSION` plus a template). Consent time is recorded when the customer submits the payment with the box ticked | Store the full text per card; record consent time at save | Small records, and the exact text shown can be found from its version. Submission is the moment of consent | FR-2, OQ-1 |
| DD-16 | A `SAVED_CARDS_ENABLED` feature flag, default off until release | No flag | Allows a dark launch and an instant rollback without a deploy | Rollout |
| DD-17 | The API and pages expose the shop's saved card UUIDs, never Stripe payment method IDs | Expose `pm_…` IDs | Less to leak, and the ownership check is always against the shop's table | NFR-2 |
| DD-18 | Account deletion purges at once through a hook, with an hourly sweeper retry and an alert at 12 hours | Purge only from a nightly job | Meets the 24-hour target even when Stripe has short outages | NFR-7 |
| DD-19 | When saving fails after payment, detach the new payment method (best effort, the sweeper retries) and don't save it later | Retry the save later | The customer was told the card wasn't saved (FR-12), and no orphaned cards are left in Stripe (data minimisation) | FR-12, A5 |

## 14. Testing approach

Levels: **unit** (pytest, `FakeGateway`, no DB except where noted), **integration** (pytest,
FastAPI `TestClient`, real PostgreSQL from `docker-compose`, `FakeGateway`), **end to end**
(Playwright for Python, a running app, Stripe test mode with `stripe listen` forwarding webhooks;
skipped when `STRIPE_TEST_SECRET_KEY` isn't set). Test data: factories for customers and saved
cards, and Stripe test cards (`4242…` no 3-D Secure, `4000 0027 6000 3184` 3-D Secure required,
`4000 0000 0000 0002` declined).

| AC | Test level | How it will be verified |
| --- | --- | --- |
| AC-1 | Integration + end to end | Integration: a customer with no cards; IF-3 with `save_card: true`, then a fake succeeded PaymentIntent, then IF-4. Asserts a row with brand, last 4, expiry, `consent_at`, `consent_text_version`, `is_default = true`, and a `card_saved` audit row. End to end: the same flow with card `4242…` in test mode. |
| AC-2 | Integration | IF-3 with `save_card: false`, then a succeeded PaymentIntent, then IF-4. Asserts no `saved_card` row, no Stripe customer update with `setup_future_usage` (fake records the calls), and outcome `not_requested`. |
| AC-3 | Integration + end to end | The fake PaymentIntent is `requires_payment_method` (declined). Asserts IF-4 returns 402, the order isn't paid, and no card is saved. End to end with `4000 0000 0000 0002`. |
| AC-4 | Integration + end to end | 2 saved cards, one default. IF-1 HTML has both with brand, last 4 and `MM/YY`, a "Default" label on one, and that radio `checked`. Playwright checks the visible page. |
| AC-5 | End to end + integration | Test mode: a saved `4242…` card, pay; asserts no card or CVV fields shown, and the order is paid. Integration: IF-3 `saved_card` sets `payment_method` on the PaymentIntent (fake). |
| AC-6 | End to end | Test mode with the 3-D Secure card: complete the challenge, then the order is paid. Repeat, failing the challenge: no payment and back on the payment step with the message. Covers NFR-3 with every 3-D Secure test card in Stripe's list. |
| AC-7 | Integration + end to end | IF-7 HTML lists the cards with the details and label. Asserts no 13–19 digit sequence appears in the page source. |
| AC-8 | Unit + integration + end to end | Unit: the FR-8 rule picks the most recently saved non-expired card. Integration: 2 cards with the older one default; DELETE the default; asserts the fake detach was called, the row is gone, the other card is default, and the audit rows exist. Cancelling: Playwright cancels the dialog, so no request is sent and the list is unchanged. |
| AC-9 | Integration + end to end | IF-9 on the non-default card; asserts the labels switch, IF-1 preselects it, and a `default_changed` audit row exists. |
| AC-10 | Integration + end to end | 5 saved cards: IF-1 box is `disabled` with the message, IF-3 `save_card: true` returns 409, and a payment without saving completes. Race: two concurrent `save_from_payment` calls at 4 cards leave exactly 5 (DB lock test). |
| AC-11 | Integration + end to end | The fake returns the same fingerprint for a new payment method. After saving: one row, new payment method ID and expiry, and the old payment method detached. End to end: the same test card entered twice gives one entry (Stripe test cards share fingerprints). |
| AC-12 | Unit + integration | Unit: `is_expired` at month boundaries (last day of the month, first day of the next, December to January). Integration: an expired card is labelled, its radio disabled, IF-3 and IF-9 return `409 card_expired`, and IF-8 deletes it. Then a signed `payment_method.automatically_updated` event with a new expiry makes it selectable. |
| AC-13 | Integration | The fake gateway raises on `retrieve_card` after a successful payment. Asserts the order is paid, the outcome is `failed`, detach was attempted, and IF-5 shows the message. Also with the limit reached in between: outcome `limit_reached`. |
| AC-14 | Integration + end to end | A guest session: IF-1 has no tick box and no saved-card list. IF-3 with `save_card` or `saved_card` returns 401. |
| AC-15 | Integration | A signed-in checkout with a saved card, then save and delete a card. Asserts `analytics_event` rows `checkout_started`, `checkout_completed` and `payment_method_used` (saved_card), `card_saved` and `card_deleted`, each with `signed_in = true`. A guest checkout gives `signed_in = false`. |
| AC-16 | Integration | Customer A calls IF-3 (`saved_card`), IF-8 and IF-9 with customer B's card ID, and IF-6 lists only A's cards. Each returns 404, and B's row and Stripe payment method are unchanged. A parametrised test covers every saved-card endpoint (NFR-2: 100%). |

Also checked for the NFRs: the PAN scan of the test-run logs and a DB dump (NFR-1); axe-core on
IF-1, IF-5 and IF-7 in every state, plus a manual keyboard and screen-reader checklist (NFR-5);
the Playwright browser matrix (NFR-6); a 24-hour purge test with a simulated Stripe outage,
using the fake and a frozen clock (NFR-7); a list latency check with a load tool (NFR-4); and
audit-row assertions in AC-1, AC-8 and AC-9 (NFR-8).

## 15. Rollout

- **Feature flag** `SAVED_CARDS_ENABLED` (default `false`, DD-16). When it is off, checkout works
  for new cards only (no save box or saved cards), `/api/me/payment-methods*` returns 404 and the
  account page link is hidden. Webhooks are still processed, so data stays consistent.
- **Order**: apply migrations 0001 to 0003. Deploy the app with the flag off. Register the Stripe
  webhook endpoint for the 5 event types and set `STRIPE_WEBHOOK_SECRET`. Schedule the hourly
  sweeper. Run the pre-release PAN scan and accessibility checks. Turn the flag on. Measuring the
  analytics baseline before launch depends on requirements OQ-2.
- **Backward compatibility**: everything is new; there are no existing clients or data.
- **Rollback**: turn the flag off. Cards already saved stay in Stripe and the shop's DB, and are
  shown again when the flag returns. A full removal would be a one-off script that detaches all
  payment methods and deletes the Stripe customers before downgrading the migrations.
- **Pipeline note**: the implementation phase writes code in `shop/`, outside its phase folder.
  The pipeline config (`.claude/sdlc-pipeline.json`) must allow this, for example through
  `extra_writable`, before phase 3 runs (R-9).

## 16. Implementation plan

| ID | Task | Delivers | Depends on |
| --- | --- | --- | --- |
| T-1 | Scaffold `shop/`: `pyproject.toml`, settings (C-12), DB session, Alembic, `docker-compose.yml` (PostgreSQL 16), pytest config, JSON logging with the PAN redaction filter and metrics (C-13) | C-12, C-13, DD-1, DD-2 | — |
| T-2 | Minimal host services: session cookie, CSRF and test sign-in (C-7); customers with account deletion, cart and orders (C-8); audit log (C-9); analytics sink (C-10); migration 0001 | C-7, C-8, C-9, C-10, IF-12, DD-4 | T-1 |
| T-3 | Saved-card models and repository, migration 0002 (constraints and indexes), customer-scoped queries | C-2, BR-1, BR-4, BR-6 | T-2 |
| T-4 | `PaymentGateway` interface, `StripeGateway` (pinned API version, retries, timeouts, idempotency keys, error mapping), `FakeGateway` | C-3, IF-13, DD-9 | T-1 |
| T-5 | Saved card service and rules: `is_expired`, list (with expired-default replacement), `save_from_payment` (lock, limit, duplicates, default, consent, audit), `delete` (detach, FR-8 default, audit), `set_default`, `apply_card_update`, plus unit tests | C-1, FR-2, FR-7, FR-8, FR-9, FR-10, FR-11, BR-1 to BR-6, NFR-8, DD-10 to DD-14 | T-3, T-4 |
| T-6 | Checkout payment API: IF-2, IF-3 (Stripe customer creation, `setup_future_usage`, consent), IF-4 `complete_order` (idempotent, save outcome, analytics), integration tests | C-4, IF-2, IF-3, IF-4, FR-1, FR-2, FR-4, FR-9, FR-12, DD-6, DD-7, DD-15, DD-19 | T-5 |
| T-7 | Checkout pages and `checkout.js`: payment step (saved-card radios, tick box and disabled state, Payment Element, unavailable fallback), 3-D Secure handling and `return_url`, confirmation page, CSP | C-4, IF-1, IF-5, FR-3, FR-4, FR-12, FR-13, NFR-1, NFR-5 | T-6 |
| T-8 | Payment methods API (IF-6, IF-8, IF-9) and page (IF-7) with the delete `<dialog>`, default button and live region, integration tests including authorisation | C-5, IF-6 to IF-9, FR-5, FR-6, FR-7, NFR-2, NFR-5 | T-5 |
| T-9 | Stripe webhook endpoint: signature check, `processed_webhook_event` (migration 0003), handlers for the 5 event types | C-6, IF-10, FR-11, DD-7, DD-8 | T-6 |
| T-10 | Purge and reconcile: `request_purge` hook from account deletion, hourly sweep job, orphan detach | C-11, IF-11, NFR-7, DD-18, DD-19 | T-5, T-2 |
| T-11 | Analytics events wiring across checkout and saved cards (FR-14), with `signed_in` | C-10, FR-14 | T-6, T-8 |
| T-12 | Metrics, alerts definitions (as documented rules), feature flag gating across pages and APIs | C-12, C-13, DD-16 | T-7, T-8, T-9 |
| T-13 | Playwright end-to-end suite (Stripe test mode, `stripe listen`), browser matrix, axe-core checks | AC-1 to AC-16, NFR-3, NFR-5, NFR-6 | T-7, T-8, T-9 |
| T-14 | Release checks: `shop/tools/pan_scan.py` (logs and DB dump), list latency check, README for running the shop and its tests | NFR-1, NFR-4 | T-13 |

## 17. Risks

| ID | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| R-1 | Requirements OQ-1: the story's motivation is mobile abandonment, but only desktop web is in scope | The business goal may be only partly met | The server-side design (C-1, IF-3, IF-6 to IF-9) is client-neutral, so mobile web could reuse it later. Product owner to decide |
| R-2 | Requirements OQ-2: there is no baseline for signed-in desktop abandonment | The 10% target can't be judged | FR-14 events are recorded from the first deploy with the flag off, so a baseline can be measured before launch |
| R-3 | Requirements OQ-3, now settled by Q1 to Q3 as a new app. If a real shop app appears later, its accounts, orders and audit differ from the minimal host | Integration work later | Host services sit behind `Protocol`s (IF-12). Story tables are separate from host tables |
| R-4 | Stripe customers are created when the box is ticked, even if the payment then fails (DD-13) | Empty Stripe customers | The customer is reused on later attempts and deleted with the account (IF-11) |
| R-5 | Webhooks are delayed or misconfigured | Expiry updates (FR-11) and backup saves are delayed | Alerts on webhook errors. Finalisation is synchronous anyway (DD-7). The rollout checklist registers the endpoint |
| R-6 | Orphaned payment methods in Stripe after save failures or partial deletes | Card data kept longer than needed | Best-effort detach plus the hourly sweeper (DD-19). The `resource_missing`-tolerant detach makes retries safe |
| R-7 | Consent wording isn't approved by Legal before release (OQ-1) | Release blocked, or the wrong text recorded | The text and its version are configuration (DD-15), so the approved text can be dropped in without code changes |
| R-8 | Safari isn't fully covered by WebKit in Playwright | Safari-only bugs | A manual smoke test on the latest 2 Safari versions before release |
| R-9 | The pipeline doesn't allow the implementation phase to write in `shop/` yet | Phase 3 is blocked by `guard_agents.py` | Add `shop/` to the implementation phase's `extra_writable` before phase 3 |
| R-10 | Card updater (`automatically_updated`) depends on issuer and network participation | Some reissued cards stay "Expired" | The customer can delete the card and save the new one at checkout (FR-11 only requires using Stripe's update when it comes) |
| R-11 | Stripe test-mode keys aren't available in the testing phase | NFR-3 and the end-to-end ACs can't be verified for real | The end-to-end suite is skipped and reported as not run. The testing phase must flag it |

## 18. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A-1 | "Today" for expiry (BR-5) is the current date in UTC | Requirements don't give a time zone. UTC is the simplest, and it differs from local time by at most a day at month end |
| A-2 | Consent is given, and its time recorded, when the customer submits the payment with the box ticked (IF-3). The card's `consent_at` keeps that time even though the row is written after authorisation | That's the moment the customer acts. FR-2 asks for the consent time, not the save time |
| A-3 | When saved cards can't be loaded, the save tick box is also hidden, because the 5-card limit can't be checked | Prevents breaking BR-1. The payment still goes ahead, as the error table requires |
| A-4 | When a customer has no default and one of their cards becomes usable again (an expiry update), or a duplicate save refreshes an expired card, that card becomes the default | Extends FR-7's intent that a usable default exists whenever possible. Requirements are silent |
| A-5 | A duplicate save (FR-10) also refreshes `consent_at` and `consent_text_version` to the new consent | The customer has just consented again with the current text |
| A-6 | The minimal cart has a server-side total in one currency, and there is no tax or shipping logic | Out of the story's scope (Q3) |
| A-7 | Stripe API version is pinned in configuration, at the latest version available when implementation starts | Stable behaviour for tests and webhooks |

## 19. Open questions

| ID | Question | Impact | Owner |
| --- | --- | --- | --- |
| OQ-1 | What is the approved consent text for "Save this card for future purchases", and its first version identifier? | Needed before release. The design uses a placeholder text and version until then (DD-15, R-7) | Legal / privacy |
| OQ-2 | How long should audit events (NFR-8) and analytics events (FR-14) be kept? | The tables have no retention job yet. Doesn't block implementation | Compliance / product owner |

## 20. Issues found in the requirements

| Requirement | Issue | Effect on the design |
| --- | --- | --- |
| BR-4, FR-8, FR-11 | BR-4 says an expired card can't be the default, but FR-8 only covers deleting the default. It isn't specified what happens when the default card expires | DD-12: when cards are listed, an expired default is replaced using the FR-8 rule (most recently saved non-expired card, or none) and audited as a system change. To confirm or change when the requirements are next revised |
| A4 (requirements), section 7 Data | "One Stripe customer per account, created when the customer first saves a card". With saving during payment, the Stripe customer must exist before the payment is authorised, so it is created when the customer first ticks the save box, even if that payment then fails | DD-13 and R-4: created at the first save attempt and reused. No change to what the shop stores |

## 21. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | The repo holds only the pipeline. Where should SHOP-142 be built? | New app in this repo | User (via orchestrator) → DD-1 |
| Q2 | Which stack for the new code? | Python FastAPI + PostgreSQL (SQLAlchemy, Alembic, Jinja and Stripe.js, pytest) | User → DD-2, DD-3 |
| Q3 | How much of the host system (sign-in, checkout and orders, audit, analytics) should the story build? | Minimal host behind interfaces | User → DD-4 |
| Q4 | Stripe Payment Element (embedded) or Stripe Checkout (hosted)? | Stripe Payment Element | User → DD-5 |
| Q5 | When should the shop record the saved card: synchronously, by webhook, or both? | Synchronously, with the webhook as a backup | User → DD-7 |
| Q6 | Read saved cards from the shop's DB (webhook sync) or from Stripe on each list? | Own DB, webhook sync | User → DD-8 |
| Q7 | Will a Stripe test-mode account be available for testing? | Test keys plus mocks | User → DD-9 |

## 22. Traceability

| Requirement | Components | Interfaces | Decisions | Tasks | Tests (AC) |
| --- | --- | --- | --- | --- | --- |
| FR-1 | C-1, C-3, C-4 | IF-1, IF-2, IF-3, IF-4, IF-13 | DD-5, DD-6, DD-7 | T-5, T-6, T-7 | AC-1, AC-2, AC-3 |
| FR-2 | C-1, C-4 | IF-3, IF-4 | DD-15 | T-5, T-6 | AC-1 |
| FR-3 | C-1, C-4 | IF-1, IF-6 | DD-8, DD-12 | T-5, T-7 | AC-4 |
| FR-4 | C-3, C-4 | IF-3, IF-4, IF-13 | DD-5, DD-6 | T-6, T-7 | AC-5, AC-6 |
| FR-5 | C-5 | IF-6, IF-7 | DD-8, DD-17 | T-8 | AC-7 |
| FR-6 | C-1, C-3, C-5 | IF-7, IF-8, IF-13 | DD-14 | T-5, T-8 | AC-8 |
| FR-7 | C-1, C-5 | IF-4, IF-7, IF-9 | DD-10 | T-5, T-8 | AC-1, AC-9 |
| FR-8 | C-1 | IF-8 | DD-10, DD-12 | T-5 | AC-8 |
| FR-9 | C-1, C-4 | IF-1, IF-3, IF-4 | DD-10 | T-5, T-6, T-7 | AC-10 |
| FR-10 | C-1, C-2, C-3 | IF-4, IF-13 | DD-11 | T-3, T-5 | AC-11 |
| FR-11 | C-1, C-6 | IF-1, IF-6, IF-7, IF-9, IF-10 | DD-8, DD-12 | T-5, T-9 | AC-12 |
| FR-12 | C-1, C-4, C-6 | IF-4, IF-5, IF-10 | DD-7, DD-19 | T-6, T-7, T-9 | AC-13 |
| FR-13 | C-4, C-7 | IF-1, IF-3 | DD-4 | T-2, T-7 | AC-14 |
| FR-14 | C-4, C-5, C-10 | IF-1, IF-4, IF-8, IF-12 | DD-4 | T-2, T-11 | AC-15 |
| NFR-1 | C-3, C-4, C-13 | IF-1, IF-3, IF-13 | DD-5, DD-17 | T-1, T-7, T-14 | AC-7, PAN scan |
| NFR-2 | C-2, C-5, C-7 | IF-3, IF-6, IF-8, IF-9 | DD-17 | T-3, T-8 | AC-16 |
| NFR-3 | C-3, C-4 | IF-3, IF-4 | DD-6, DD-9 | T-7, T-13 | AC-6 |
| NFR-4 | C-1, C-2 | IF-1, IF-6, IF-7 | DD-8 | T-3, T-14 | AC-4, AC-7, latency check |
| NFR-5 | C-4, C-5 | IF-1, IF-5, IF-7 | DD-3 | T-7, T-8, T-13 | AC-4, AC-7, AC-8, AC-10, axe-core and manual checks |
| NFR-6 | C-4, C-5 | IF-1, IF-5, IF-7 | DD-3 | T-13 | All ACs in the Playwright browser matrix |
| NFR-7 | C-1, C-11 | IF-8, IF-11 | DD-14, DD-18 | T-10 | AC-8, purge test |
| NFR-8 | C-1, C-9 | IF-8, IF-9, IF-12 | DD-10, DD-12 | T-2, T-5 | AC-1, AC-8, AC-9 |

## 23. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Initial draft from requirements v1.1, after 2 rounds of design questions (Q1–Q7) | Design agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
