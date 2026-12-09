---
story_id: SHOP-151
title: "Add a delivery note to an order"
phase: requirements
status: Approved               # Draft | Approved
version: "1.0"
source: "01-requirements/source/SHOP-151-order-delivery-note.docx"
original_source: "story/SHOP-151-order-delivery-note.docx"
inputs: []
prepared_by: Requirements agent (/requirements skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-09
open_questions: 0
tools_used_source: "tool-usage log"
tools_used:
  - by: orchestrator
    tool: Bash
    calls: 3
    used_for: "python scripts/tool_usage.py, f=docs/sdlc/SHOP-151/01-requirements/requirements.md"
  - by: orchestrator
    tool: Agent
    calls: 1
    used_for: "requirements-analyst"
  - by: requirements-analyst
    tool: Bash
    calls: 2
    used_for: "python scripts/read_story.py, mkdir -p"
  - by: orchestrator
    tool: AskUserQuestion
    calls: 2
    used_for: "4 question(s), 3 question(s)"
  - by: orchestrator
    tool: ToolSearch
    calls: 1
  - by: orchestrator
    tool: SendMessage
    calls: 2
  - by: requirements-analyst
    tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-151/01-requirements/requirements.md"
---

# Requirements: SHOP-151 — Add a delivery note to an order

## 1. Summary

Customers want to give the delivery driver a short instruction, such as "side gate is open", so that their parcel is left in the right place. At the moment they phone support, and support copies the instruction into the order by hand. That is about 40 calls a week. This story lets the customer add an optional plain-text note when placing an order and change it until the order is out for delivery. The note is shown on the driver's delivery sheet and, read-only, to support. This is the first code in `shop/`, so the story also builds the minimal order stand-ins the note needs. It uses no new external services.

## 2. Source story

> # SHOP-151: Add a delivery note to an order
>
> ## User story
>
> As a customer, I want to add a short note to my order for the delivery driver so that my parcel is left in the right place.
>
> ## Background
>
> Drivers often can't find the door or leave parcels in the rain. Customers currently phone support to pass on instructions like “leave it with the neighbour at number 12” or “side gate is open”, and support copies them into the order by hand. Around 40 such calls a week.
>
> ## Acceptance criteria
>
> - Customer can add a note when placing an order.
> - Customer can change the note later.
> - The note appears on the driver's delivery sheet.
> - The note shouldn't be too long.
> - Don't allow anything harmful in the note.
>
> ## Notes
>
> - Support would like to see the note on the order too.
> - Keep it simple: no new external services. Notes don't need to be translated.
> - There is no shop code in this repository yet, so this story will be the first code in shop/.

## 3. Scope

### In scope

- An optional delivery note (at most 250 characters, plain text) that the customer enters when placing an order (Q1).
- Adding, changing or clearing the note on the customer's own order until the order is out for delivery (Q2).
- Protection against injection and markup: the note is stored as plain text, always escaped when shown, and control characters are rejected (Q3).
- Storing the time the note was last changed, and showing it to support (Q7).
- A delivery sheet listing every order that is out for delivery, with its note (Q6).
- A read-only support order view that shows the note (Q5).
- Minimal stand-ins in `shop/` for what the note needs: an order record (ID, customer, delivery address, status), a simple stand-in for order placement, a way to identify the customer who owns an order, and a way to change an order's status (Q4).

### Out of scope

- Real customer sign-in, checkout, payment and order fulfilment (Q4; separate stories).
- Support editing notes on a customer's behalf (Q5).
- Delivery sheets per driver or per route, driver records and order assignment (Q6; a later routing story).
- Full note change history. Only the last-changed time is kept (Q7).
- Blocking links, a profanity word list, and warnings about personal data in the note (Q3: not selected).
- Translating notes (story).
- Any new external service, such as moderation APIs or notification services (story).
- Notifying the driver or customer when a note changes.

## 4. Actors and permissions

| Actor | Description | Permissions |
| --- | --- | --- |
| Customer | The person who places the order. They are identified by the stand-in customer identification (A1). | Sets a note when placing an order. Views, adds, changes and clears the note on their **own** orders while the order's status is Placed. |
| Driver / dispatch | The person who uses the delivery sheet. There is no driver login in this story. | Reads the delivery sheet (orders that are out for delivery, with their notes). Cannot change notes. |
| Support agent | A customer support staff member. There is no staff login in this story (A1). | Reads the note and its last-changed time on the support order view. Cannot change notes (Q5). |

## 5. Functional requirements

| ID | Requirement | Priority | Source |
| --- | --- | --- | --- |
| FR-1 | The system must provide a minimal order record holding an order ID, the owning customer's ID, a delivery address, a status (Placed, Out for delivery, Delivered, Cancelled), the delivery note, and the note's last-changed time. | Must | Q4, A2 |
| FR-2 | The system must provide a stand-in for placing an order. It must create an order with status Placed and accept an optional delivery note. | Must | Story, Q1, Q4 |
| FR-3 | The system must validate every note it receives, both at placement and when the note is changed, against BR-1 to BR-5. It must reject an invalid note with a message that names the rule broken, and it must save nothing from the rejected request. | Must | Story, Q1, Q3 |
| FR-4 | The customer must be able to view the current note on their own order, and add, change or clear it while the order's status is Placed. | Must | Story, Q2 |
| FR-5 | The system must reject any change to a note when the order's status is Out for delivery, Delivered or Cancelled, and leave the stored note unchanged. | Must | Q2, A3 |
| FR-6 | The system must reject a note change by anyone other than the customer who owns the order, and leave the stored note unchanged. | Must | Q5, A1 |
| FR-7 | The system must record the date and time of every successful note save, including a save at placement and clearing the note. | Must | Q7 |
| FR-8 | The system must produce a delivery sheet that lists every order whose status is Out for delivery, with its order ID, delivery address and note, or "No note" when there is none. | Must | Story, Q6 |
| FR-9 | The system must provide a read-only support order view that shows the order's ID, status, delivery address, note (or "No note") and the note's last-changed time. | Must | Story, Q5, Q7 |
| FR-10 | Everywhere the note is shown (delivery sheet, support view, customer view), it must appear as literal plain text. Markup in the note must never be interpreted or run. | Must | Q3 |
| FR-11 | The system must provide a stand-in way to change an order's status (for example, Placed to Out for delivery). It replaces real fulfilment, so the editing window and the delivery sheet can be tested. | Must | Q4 |

## 6. Business rules and validation

| ID | Rule | Source |
| --- | --- | --- |
| BR-1 | The note is optional. An empty note, a missing note or a note made only of whitespace means "no note" and is stored as no note. | Q1 |
| BR-2 | Leading and trailing whitespace is removed before the note is checked and stored. | Assumption A4 |
| BR-3 | After trimming, the note may have at most 250 characters, counted as Unicode code points. A 250-character note is accepted. A 251-character note is rejected, never silently truncated. | Q1, A5 |
| BR-4 | The note must not contain control characters (Unicode category Cc, including line breaks and tabs). A note that contains one is rejected. | Q3, A6 |
| BR-5 | Characters such as `<`, `>`, `&` and quotes are allowed. They are stored exactly as entered and are escaped whenever the note is shown, so they appear as literal text. | Q3 |
| BR-6 | A note can be added, changed or cleared only while the order's status is Placed. From Out for delivery onwards, and for Cancelled orders, it is read-only. | Q2, A3 |
| BR-7 | Only the customer who owns the order may change its note. Support and drivers have read-only access. | Q5, A1 |
| BR-8 | The last-changed time is set on every successful save, including at placement and when the note is cleared. Rejected attempts do not change it. An order placed without a note has no last-changed time. | Q7 |
| BR-9 | Notes in any language or script are accepted, stored and shown unchanged. They are not translated. | Story |

## 7. Data

What exists in the repository: this repository holds only the SDLC pipeline (Python scripts and hooks). There is no shop code, database or order data yet, so nothing needs to be migrated (Repo, story).

**Order** (minimal stand-in, FR-1):

| Field | Type / format | Notes |
| --- | --- | --- |
| order_id | Unique identifier | Created at placement. |
| customer_id | Identifier | The owning customer (A1). |
| delivery_address | Free text | Single field in the stand-in (A7). |
| status | One of Placed, Out for delivery, Delivered, Cancelled | Placed at creation (A2). |
| delivery_note | Text, 1–250 characters, or none | Plain text, stored as entered after trimming (BR-1 to BR-5). |
| delivery_note_updated_at | UTC timestamp (ISO 8601), or none | Last successful note save (BR-8, A8). |

- Retention: the note is kept for as long as the order is kept. This story defines no separate retention.
- Storage technology is decided in the architecture phase, within the constraint that no new external service is used (NFR-2).

## 8. Error handling

| Situation | Expected behaviour | Related FR |
| --- | --- | --- |
| Note longer than 250 characters after trimming | The request is rejected with a message such as "The delivery note can be at most 250 characters (you entered 251)." Nothing is saved. At placement, no order is created. | FR-3 |
| Note contains a control character (for example, a line break) | The request is rejected with a message that the note may contain only a single line of text without control characters. Nothing is saved. | FR-3 |
| Note change on an order that is Out for delivery, Delivered or Cancelled | The request is rejected with a message that the note can no longer be changed because the order is <status>. The stored note and its time are unchanged. | FR-5 |
| Note change by a customer who doesn't own the order | The request is rejected as not allowed. The stored note is unchanged, and the response doesn't show the order's note. | FR-6 |
| Note change for an order ID that doesn't exist | The request is rejected as "order not found". | FR-4 |
| No orders are out for delivery | The delivery sheet shows an empty list with a message such as "No orders out for delivery." | FR-8 |

## 9. Non-functional requirements

| ID | Category | Requirement | Target |
| --- | --- | --- | --- |
| NFR-1 | Security | The note must be escaped for the output context wherever it is shown, so no script or markup from a note is ever run or rendered. | 100% of these test inputs appear as literal text on the delivery sheet, support view and customer view: `<script>alert(1)</script>`, `<b>x</b>`, `"><img src=x onerror=alert(1)>`, `&amp;` |
| NFR-2 | Constraint | No new external services: no third-party APIs, hosted databases or moderation services. | 0 outbound network calls made by the feature |
| NFR-3 | Privacy | The note may contain personal details (for example, a neighbour's house number). Its text must not be written to application logs. | 0 occurrences of note text in logs during the test run |
| NFR-4 | Performance | Validating and saving a note, and producing the delivery sheet, must be quick on the local stand-in. | Note save under 200 ms; delivery sheet with 500 orders under 1 s, on a developer machine |
| NFR-5 | Internationalisation | Notes in any script, including accented letters, non-Latin scripts and emoji, are stored and shown without loss. | Round-trip test with `Côté jardin`, `門の横`, `🚪 side door` returns identical text |
| NFR-6 | Testability | Each business rule BR-1 to BR-9 has at least one automated unit test, including the 250/251 boundary. | 100% of BRs covered; tests run with the project's standard test command |
| NFR-7 | Usability | Validation messages name the rule broken and the limit, so the customer can correct the note without help. | Every rejection message in section 8 includes the rule and, for length, the limit and the length entered |

## 10. Integrations and dependencies

- No external integrations (NFR-2).
- This is the first code in `shop/`: there are no existing orders, customers, sign-in, delivery sheets or support views to reuse (Repo). The minimal stand-ins (FR-1, FR-2, FR-11, A1) cover this. Later stories for real sign-in, checkout and fulfilment will replace them.
- The tech stack for `shop/` isn't defined in the repository. The architecture phase chooses it (the repository's existing tooling is Python 3.10+, standard library).

## 11. Acceptance criteria

### AC-1: Place an order with a note (verifies FR-1, FR-2, FR-7)

- **Given** a customer placing an order with delivery address "12 High St"
- **When** they place it with the note "Side gate is open"
- **Then** an order is created with status Placed, owned by that customer, with note "Side gate is open" and a last-changed time equal to the placement time

### AC-2: Place an order without a note (verifies FR-2, FR-7)

- **Given** a customer placing an order
- **When** they place it with no note, an empty note or a note of only spaces
- **Then** the order is created with no note and no last-changed time

### AC-3: Length limit (verifies FR-3)

- **Given** a customer placing an order or changing a note on a Placed order
- **When** the note is exactly 250 characters after trimming
- **Then** it is accepted and stored unchanged
- **And when** the note is 251 characters after trimming
- **Then** it is rejected with a message stating the 250-character limit and the length entered, nothing is saved, and at placement no order is created

### AC-4: Whitespace trimmed (verifies FR-3)

- **Given** a customer on a Placed order
- **When** they save the note "  Leave with number 12  "
- **Then** the stored note is "Leave with number 12"

### AC-5: Control characters rejected (verifies FR-3)

- **Given** a customer on a Placed order with note "Side gate"
- **When** they save a note that contains a line break or a tab
- **Then** the request is rejected with a message about allowed characters, and the stored note is still "Side gate"

### AC-6: Change and clear the note while Placed (verifies FR-4, FR-7)

- **Given** a customer's own order with status Placed and note "Side gate is open"
- **When** they view the order
- **Then** they see the current note "Side gate is open"
- **And when** they change it to "Leave with number 12"
- **Then** the stored note is "Leave with number 12" and the last-changed time is updated
- **And when** they clear it
- **Then** the order has no note and the last-changed time is updated again

### AC-7: No changes once out for delivery (verifies FR-5, FR-11)

- **Given** an order with note "Side gate is open" whose status has been changed to Out for delivery (or Delivered, or Cancelled)
- **When** its customer tries to change or clear the note
- **Then** the request is rejected with a message that the note can no longer be changed, and the note and its last-changed time are unchanged

### AC-8: Only the owner can change the note (verifies FR-6)

- **Given** a Placed order owned by customer A with note "Side gate is open"
- **When** customer B tries to change its note
- **Then** the request is rejected as not allowed, and the note and its last-changed time are unchanged

### AC-9: Delivery sheet (verifies FR-8, FR-11)

- **Given** order 1 (Out for delivery, note "Side gate is open"), order 2 (Out for delivery, no note) and order 3 (Placed, note "Ring twice")
- **When** the delivery sheet is produced
- **Then** it lists orders 1 and 2 with their IDs and delivery addresses, shows "Side gate is open" for order 1 and "No note" for order 2, and does not list order 3
- **And when** no order is out for delivery
- **Then** the sheet says "No orders out for delivery."

### AC-10: Support view is read-only (verifies FR-9)

- **Given** an order with note "Leave with number 12" last changed at a known time
- **When** a support agent opens the support order view
- **Then** they see the order ID, status, delivery address, the note and its last-changed time, and the view offers no way to change the note

### AC-11: Markup shown as text (verifies FR-10, FR-3)

- **Given** a Placed order
- **When** the customer saves the note `<script>alert(1)</script> & "gate"`
- **Then** the note is accepted and stored exactly as entered
- **And** the delivery sheet (once the order is Out for delivery), the support view and the customer view show it as literal text, and no script runs and no markup is rendered

### AC-12: Any language accepted (verifies FR-3, FR-4)

- **Given** a Placed order
- **When** the customer saves the note "門の横 🚪 Côté jardin"
- **Then** it is accepted and shown unchanged on every view

## 12. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A1 | There is no real sign-in. The customer is identified by a customer ID passed to the stand-in, and the system checks it against the order's owner. Support and driver views need no login in this story. | Follows from Q4 (minimal stand-ins, no login system) and Q5 (support view-only). Real authentication is a separate story. |
| A2 | Order statuses are Placed, Out for delivery, Delivered and Cancelled. A new order starts as Placed. | Q4 minimal order model. These are the smallest set that the editing window (Q2) and the delivery sheet (Q6) need. |
| A3 | Cancelled orders are also read-only. | Q2 stops editing at out for delivery. Editing a note on a cancelled order serves no purpose. |
| A4 | Leading and trailing whitespace is trimmed before the note is checked. | Industry default. It stops invisible padding from using up the limit. |
| A5 | Length is counted in Unicode code points, not bytes. | Q1 gives a character limit, and BR-9 accepts any script. |
| A6 | A note is a single line: line breaks and tabs count as control characters and are rejected. | Q3 (reject control characters). It keeps one line per order on the delivery sheet. |
| A7 | In the stand-in, the delivery address is one free-text field. | Q4 minimal stand-ins. Address validation isn't part of this story. |
| A8 | Times are stored in UTC (ISO 8601). | Industry default. |
| A9 | The note text is not written to logs. | Privacy default, because notes can contain personal details (NFR-3). |

## 13. Open questions

None.

## 14. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | The story says the note "shouldn't be too long". What is the maximum length, and is the note optional? | Optional, max 250 characters | User |
| Q2 | Until when can the customer change the note? | Until the order is out for delivery | User |
| Q3 | What does "harmful" mean: what should the note be protected against? | Injection and markup only (plain text, escaped on output, control characters rejected). Links, profanity list and personal-data warning were not selected. | User |
| Q4 | How much of orders, customers, sign-in, delivery sheet and support view should this story build? | Minimal stand-ins | User |
| Q5 | Can support only view the note, or also edit it? | View only | User |
| Q6 | What does the delivery sheet show? | All orders that are out for delivery (no grouping by driver) | User |
| Q7 | Should note changes be recorded? | Last-changed time only | User |

## 15. Traceability

| FR | Acceptance criteria | Business rules | NFRs |
| --- | --- | --- | --- |
| FR-1 | AC-1 | BR-6 | NFR-2 |
| FR-2 | AC-1, AC-2 | BR-1 | NFR-4 |
| FR-3 | AC-3, AC-4, AC-5, AC-11, AC-12 | BR-1, BR-2, BR-3, BR-4, BR-5, BR-9 | NFR-5, NFR-6, NFR-7 |
| FR-4 | AC-6, AC-12 | BR-6, BR-7 | NFR-4 |
| FR-5 | AC-7 | BR-6 | NFR-7 |
| FR-6 | AC-8 | BR-7 | NFR-3 |
| FR-7 | AC-1, AC-2, AC-6 | BR-8 | None |
| FR-8 | AC-9 | BR-5 | NFR-1, NFR-4 |
| FR-9 | AC-10 | BR-7, BR-8 | NFR-1 |
| FR-10 | AC-11 | BR-5 | NFR-1 |
| FR-11 | AC-7, AC-9 | BR-6 | None |

## 16. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-09 | Initial draft from story/SHOP-151-order-delivery-note.docx and clarifications Q1–Q7 | Requirements agent |
| 1.0 | 2026-12-09 | Approved | Vivek Sharma |
