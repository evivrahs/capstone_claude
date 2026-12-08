---
story_id: SHOP-142
title: "Save payment cards for faster checkout"
phase: requirements
status: Approved               # Draft | Approved
version: "1.1"
source: "01-requirements/source/SHOP-142-saved-cards.docx"
original_source: "samples/SHOP-142-saved-cards.docx"
prepared_by: Requirements agent (/requirements skill)
model: claude-opus-5-5
approved_by: Vivek Sharma
approved_on: 2026-12-08
open_questions: 3
tools_used_source: "reconstructed from the session transcript (this run predates the tool-usage log)"
tools_used:
  - tool: Bash
    calls: 2
    used_for: "python scripts/read_story.py, sed"
  - tool: AskUserQuestion
    calls: 4
    used_for: "3 rounds of clarifying questions, 1 approval question"
  - tool: Write
    calls: 1
    used_for: "docs/sdlc/SHOP-142/requirements.md"
---

# Requirements: SHOP-142 — Save payment cards for faster checkout

## 1. Summary

Signed-in customers on desktop web can save a payment card during checkout, with their
explicit consent, and pay with it on later purchases without typing in the card details again.
Card data is held only by Stripe; the shop stores only Stripe's references and display
details (brand, last 4 digits, expiry). Customers manage their cards, including a default
card, on a "Payment methods" account page. The goal is to reduce checkout abandonment
among returning customers.

## 2. Source story

> **SHOP-142: Save payment cards for faster checkout**
>
> **User story**
>
> As a returning customer, I want to save my credit card details so that I can check out faster next time.
>
> **Background**
>
> Customers abandon checkout because they have to re-enter card details on every purchase, especially on mobile.
>
> **Acceptance criteria**
>
> - Customer can save a card during checkout.
> - Saved cards are shown on the next checkout.
> - Customer can delete a saved card.
> - It should be secure.
>
> **Notes**
>
> We use Stripe today. Marketing would also like a default card.

## 3. Scope

### In scope

- Saving a card during checkout for signed-in customers, with opt-in consent (Q3, Q6).
- Showing and paying with saved cards at checkout, with the default card preselected (Q2, Q7).
- A "Payment methods" account page to view, delete and set the default card (Q4).
- A default card (Q2).
- Limit of 5 saved cards per customer (Q5).
- Handling of expired cards (Q8).
- Desktop web browsers (Q9).
- Analytics events needed to measure the success metric (Q10).

### Out of scope

- **Mobile web and native iOS/Android apps** (Q9). Note: the story's background says abandonment is worst on mobile; see OQ-1.
- Saving cards for guest checkout, and creating an account during checkout (Q3).
- Adding a card from the account page outside checkout. The account page only views, deletes and sets the default (Q4).
- Payment methods other than cards (wallets, bank transfers, buy now pay later).
- Storing card data in the shop's own systems (Q1).
- Charging saved cards when the customer is not present (subscriptions, automatic reorders).

## 4. Actors and permissions

| Actor | Description | Permissions |
| --- | --- | --- |
| Signed-in customer | A customer signed in to their shop account on desktop web | Save a card at checkout; pay with, view, delete and set the default of **their own** saved cards |
| Guest customer | A customer checking out without signing in | Pay by entering a card as today; cannot save a card or see saved cards |
| Stripe | External payment provider | Holds card data; creates and stores payment methods; runs 3-D Secure; sends card update events |

## 5. Functional requirements

| ID | Requirement | Priority | Source |
| --- | --- | --- | --- |
| FR-1 | At checkout, a signed-in customer paying with a new card must be offered an unticked "Save this card for future purchases" tick box. The card must be saved only if the box is ticked and the payment is successfully authorised. | Must | Story, Q3, Q6 |
| FR-2 | When a card is saved, the system must record the customer's consent with a timestamp and the version of the consent text shown. | Must | Q6 |
| FR-3 | At checkout, a signed-in customer's saved cards must be listed showing card brand, last 4 digits, expiry (MM/YY) and a "Default" label on the default card. The default card must be preselected. | Must | Story, Q2, A3 |
| FR-4 | A customer must be able to pay with a saved card without re-entering the card number or CVV. When the card's bank requires 3-D Secure, the customer must complete it before the payment is accepted. | Must | Q7 |
| FR-5 | Signed-in customers must have a "Payment methods" page in their account listing their saved cards with the same details as FR-3. | Must | Q4 |
| FR-6 | A customer must be able to delete a saved card from the Payment methods page after confirming. Deleting removes it from Stripe and from the shop's records. | Must | Story, Q4, A5 |
| FR-7 | The first card a customer saves must become their default card. The customer must be able to make any other non-expired saved card the default from the Payment methods page. | Must | Q2 |
| FR-8 | When the default card is deleted, the most recently saved remaining non-expired card must become the default. If none remains, the customer has no default. | Should | A2 |
| FR-9 | A customer must not be able to save more than 5 cards. When they already have 5, the save tick box must be disabled with a message saying to remove a card from the Payment methods page first. The payment itself must still go ahead. | Must | Q5, A6 |
| FR-10 | Saving a card whose Stripe fingerprint matches one the customer has already saved must not create a duplicate; it must update the existing card's expiry details instead. | Should | A1 |
| FR-11 | Expired cards must be shown with an "Expired" label, must not be selectable for payment or as default, and must remain deletable. If Stripe reports updated expiry details for the card, it must become usable again. | Must | Q8, A8 |
| FR-12 | If the payment succeeds but saving the card fails, the order must complete normally and the confirmation page must say the card could not be saved. | Must | Q11 |
| FR-13 | Guest customers must not be shown the save option or any saved cards. | Must | Q3 |
| FR-14 | The system must record analytics events for: checkout started, checkout completed, payment method used (saved or new card), card saved and card deleted. These must be split by signed-in status. | Must | Q10, A7 |

## 6. Business rules and validation

| ID | Rule | Source |
| --- | --- | --- |
| BR-1 | A customer may have at most 5 saved cards, including expired ones. | Q5 |
| BR-2 | The save tick box starts unticked; a card is saved only on explicit opt-in. | Q6 |
| BR-3 | Only signed-in customers can save, see or use saved cards. | Q3 |
| BR-4 | A customer has at most one default card, and an expired card cannot be the default. | Q2, Q8 |
| BR-5 | A card counts as expired after the last day of its expiry month. | Q8, A3 |
| BR-6 | Two cards with the same Stripe card fingerprint on one account are the same card. | A1 |
| BR-7 | The shop never receives, stores or logs a full card number or CVV. | Q1 |

## 7. Data

Per saved card, the shop stores only:

- Stripe customer ID (one per shop account, created when the customer first saves a card; A4)
- Stripe payment method ID
- card brand, last 4 digits, expiry month and year, and Stripe card fingerprint
- whether it is the default card
- consent timestamp and consent text version (FR-2)
- created and updated timestamps

Full card numbers and CVVs are held only by Stripe (Q1). Card details are typed into
Stripe-hosted fields.

When a card is deleted, or the customer's account is deleted, the card is removed from Stripe and the shop's record is deleted (A5, NFR-7).
No existing data needs migrating: no cards are saved today.

From the repository: there is no shop application code in this repo yet, so the tech stack and existing customer data model are not known; see OQ-3.

## 8. Error handling

| Situation | Expected behaviour | Related FR |
| --- | --- | --- |
| Payment succeeds but saving the card fails | Order completes; confirmation page says "We couldn't save your card. You can save it at your next checkout." | FR-12 |
| Payment with a saved card is declined | The usual decline message; the customer can choose another saved card or enter a new one. The order is not placed. | FR-4 |
| 3-D Secure fails or is cancelled | No payment is taken; the customer returns to the payment step with a message and can try again or use another card. | FR-4 |
| Saved cards can't be loaded (e.g. Stripe or the service is unavailable) | Checkout shows new-card entry with the message "Saved cards are unavailable right now"; the customer can still pay. | FR-3 |
| Deleting a card fails | The card stays listed; an error message is shown and the customer can retry. | FR-6 |
| Customer already has 5 saved cards | The save tick box is disabled with an explanation; the payment proceeds. | FR-9 |

## 9. Non-functional requirements

| ID | Category | Requirement | Target |
| --- | --- | --- | --- |
| NFR-1 | Security / PCI | Card details are entered only in Stripe-hosted fields; full card numbers and CVVs never reach shop servers, databases or logs. | Shop stays eligible for PCI SAQ A; zero card numbers found when logs and the database are scanned before release |
| NFR-2 | Security / authorisation | Every saved-card operation requires a signed-in session and acts only on the signed-in customer's own cards. | Requests for another customer's card return "not found"; 100% of saved-card endpoints have authorisation tests |
| NFR-3 | Compliance / SCA | Payments with saved cards support 3-D Secure when the issuer requires it. | All Stripe test cards that require 3-D Secure pass in testing |
| NFR-4 | Performance | Listing saved cards at checkout and on the account page is fast. | p95 server response under 500 ms |
| NFR-5 | Accessibility | Saved-card controls at checkout and on the account page meet WCAG 2.2 AA, including the tick box, the card list, the delete confirmation and the default selector. | No WCAG 2.2 AA failures in automated and manual checks |
| NFR-6 | Compatibility | Works in desktop browsers. | Latest 2 versions of Chrome, Edge, Firefox and Safari |
| NFR-7 | Privacy / GDPR | Consent is recorded (FR-2). Deleting a card or the account removes the card from Stripe and the shop's records. | Removal within 24 hours of an account being deleted |
| NFR-8 | Audit | Saving, deleting and changing the default card are written to the audit log with account ID, payment method ID and timestamp, and no card data. | 100% of these events logged |

## 10. Integrations and dependencies

- **Stripe**: saving a card during payment, storing customers and payment methods, Stripe-hosted card fields, 3-D Secure, removing payment methods, and card-updated events so expiry details stay current (Q1, Q7, A8).
- **Customer accounts / sign-in**: needed to tie cards to accounts (Q3).
- **Analytics**: the events in FR-14. A baseline for today's signed-in checkout abandonment rate must be measured before launch (OQ-2).
- **Legal / privacy**: wording of the consent text (FR-2).

**Success metric (Q10):** signed-in checkout abandonment on desktop web falls by 10% relative to the pre-launch baseline within 8 weeks of launch, and at least 30% of orders from signed-in returning customers use a saved card.

## 11. Acceptance criteria

### AC-1: Save a card with consent (verifies FR-1, FR-2, FR-7)

- **Given** a signed-in customer with no saved cards is paying with a new card on desktop web
- **When** they tick "Save this card for future purchases" and the payment is authorised
- **Then** the card is saved with its brand, last 4 digits and expiry, the consent timestamp and consent text version are recorded, and the card is marked as default

### AC-2: Card not saved without consent (verifies FR-1)

- **Given** a signed-in customer is paying with a new card
- **When** they leave the save tick box unticked and the payment is authorised
- **Then** no card is saved

### AC-3: Card not saved when the payment fails (verifies FR-1)

- **Given** a signed-in customer ticks the save box
- **When** the payment is declined
- **Then** no card is saved and the order is not placed

### AC-4: Saved cards shown with default preselected (verifies FR-3)

- **Given** a signed-in customer has 2 saved cards, one of them the default
- **When** they reach the payment step at checkout
- **Then** both cards are listed with brand, last 4 digits and expiry, the default carries a "Default" label and is preselected

### AC-5: Pay with a saved card (verifies FR-4)

- **Given** a signed-in customer has selected a saved card whose bank does not require 3-D Secure
- **When** they place the order
- **Then** the payment is taken without the card number or CVV being asked for, and the order is placed

### AC-6: 3-D Secure when required (verifies FR-4)

- **Given** a signed-in customer has selected a saved card whose bank requires 3-D Secure
- **When** they place the order and complete 3-D Secure
- **Then** the payment is taken and the order is placed
- **And when** they fail or cancel 3-D Secure instead, no payment is taken and they return to the payment step

### AC-7: Payment methods page (verifies FR-5)

- **Given** a signed-in customer has saved cards
- **When** they open "Payment methods" in their account
- **Then** each card is listed with brand, last 4 digits, expiry and the default label, and no full card number is visible anywhere on the page

### AC-8: Delete a card (verifies FR-6, FR-8)

- **Given** a signed-in customer has 2 saved cards and the default is the older one
- **When** they delete the default card and confirm
- **Then** it is removed from the list and from Stripe, and the remaining card becomes the default
- **And when** they cancel the confirmation instead, nothing is deleted

### AC-9: Change the default (verifies FR-7)

- **Given** a signed-in customer has 2 non-expired saved cards
- **When** they make the non-default card the default on the Payment methods page
- **Then** it shows the "Default" label, the other card does not, and it is preselected at their next checkout

### AC-10: Card limit (verifies FR-9)

- **Given** a signed-in customer has 5 saved cards
- **When** they pay with a new card
- **Then** the save tick box is disabled with a message to remove a card first, and the payment can still be completed

### AC-11: No duplicate cards (verifies FR-10)

- **Given** a signed-in customer has a saved card
- **When** they enter the same card as a new card, tick the save box and pay successfully
- **Then** they still have one entry for that card, with its expiry details updated

### AC-12: Expired card (verifies FR-11)

- **Given** a signed-in customer has a saved card whose expiry month has passed
- **When** they view checkout or the Payment methods page
- **Then** the card is labelled "Expired", cannot be selected for payment or as default, and can be deleted
- **And when** Stripe reports a new expiry date for that card, it can be selected again

### AC-13: Saving fails after payment (verifies FR-12)

- **Given** a signed-in customer ticked the save box and the payment is authorised
- **When** saving the card fails
- **Then** the order is placed and the confirmation page says the card couldn't be saved

### AC-14: Guests (verifies FR-13)

- **Given** a guest customer is at the payment step
- **When** the payment step is shown
- **Then** no save tick box and no saved cards are shown

### AC-15: Analytics events (verifies FR-14)

- **Given** analytics is enabled
- **When** a signed-in customer completes checkout with a saved card, and another saves and then deletes a card
- **Then** the checkout started, checkout completed (saved card), card saved and card deleted events are recorded, each marked with signed-in status

### AC-16: Only own cards (verifies NFR-2)

- **Given** customer A is signed in
- **When** they request, delete or set as default a card belonging to customer B
- **Then** the request fails as "not found" and customer B's card is unchanged

## 12. Assumptions

| ID | Assumption | Why |
| --- | --- | --- |
| A1 | Duplicates are detected by Stripe's card fingerprint and update the existing card instead of adding another. | Standard Stripe practice; avoids wasting the 5-card limit |
| A2 | When the default card is deleted, the most recently saved remaining non-expired card becomes the default. | Keeps checkout preselection working; a common pattern |
| A3 | Cards are shown as brand, last 4 digits and expiry (MM/YY). | Industry default and what Stripe provides |
| A4 | Each shop account has one Stripe customer, created when the customer first saves a card. | Standard Stripe model for saved cards |
| A5 | Deleting asks for confirmation and removes the card from Stripe as well as the shop's records. | Data minimisation; prevents accidental deletes |
| A6 | Reaching the card limit doesn't block payment; only saving is disabled. | Follows the choice in Q11 that a card-storage problem never costs a sale |
| A7 | The analytics events in FR-14 are enough to measure the Q10 metric. | Needed to measure the agreed metric |
| A8 | Stripe's card-updated events are used to refresh expiry details of reissued cards. | Makes the "becomes usable again" part of Q8 possible |

## 13. Open questions

| ID | Question | Impact | Owner |
| --- | --- | --- | --- |
| OQ-1 | The story says abandonment is worst on mobile, but this story covers desktop web only (Q9). When will mobile web and the apps get saved cards, and should the 10% target apply to desktop only? | The business goal may be only partly met; the success metric may need restating | Product owner |
| OQ-2 | What is today's signed-in desktop checkout abandonment rate, and who measures it before launch? | The 10% target can't be judged without a baseline | Product owner / analytics |
| OQ-3 | The shop's code is not in this repository. Which application, tech stack and customer data model will this be built on, and does it already create Stripe customers? | Needed by the design phase; may change A4 | Engineering lead |

## 14. Clarification log

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| Q1 | How should saved cards be stored, given "It should be secure"? | Stripe holds the card data; the shop keeps only Stripe IDs, brand, last 4 digits and expiry | User |
| Q2 | Is the default card Marketing asked for in scope? | Yes, in this story | User |
| Q3 | Who can save a card? | Signed-in customers only | User |
| Q4 | Where do customers see and manage saved cards? | Choose and save at checkout; view, delete and set the default on an account "Payment methods" page | User |
| Q5 | Maximum saved cards per customer? | 5 | User |
| Q6 | How is consent given? | Unticked opt-in tick box, consent recorded with a timestamp | User |
| Q7 | What must the customer do when paying with a saved card? | No CVV; 3-D Secure only when the bank requires it | User |
| Q8 | What happens to expired cards? | Shown as "Expired", not selectable, deletable; usable again if Stripe updates the expiry | User |
| Q9 | Which platforms? | Desktop web only | User |
| Q10 | How is success measured? | Signed-in checkout abandonment down 10% within 8 weeks; at least 30% of returning signed-in orders use a saved card | User |
| Q11 | What if the payment succeeds but saving the card fails? | The order goes through; confirmation says the card couldn't be saved | User |

## 15. Traceability

| FR | Acceptance criteria | Business rules | NFRs |
| --- | --- | --- | --- |
| FR-1 | AC-1, AC-2, AC-3 | BR-2, BR-3 | NFR-1 |
| FR-2 | AC-1 | BR-2 | NFR-7 |
| FR-3 | AC-4 | BR-3 | NFR-2, NFR-4, NFR-5 |
| FR-4 | AC-5, AC-6 | BR-7 | NFR-1, NFR-3 |
| FR-5 | AC-7 | BR-3 | NFR-2, NFR-4, NFR-5 |
| FR-6 | AC-8 | — | NFR-2, NFR-7, NFR-8 |
| FR-7 | AC-1, AC-9 | BR-4 | NFR-2, NFR-8 |
| FR-8 | AC-8 | BR-4 | — |
| FR-9 | AC-10 | BR-1 | — |
| FR-10 | AC-11 | BR-6 | — |
| FR-11 | AC-12 | BR-4, BR-5 | — |
| FR-12 | AC-13 | — | — |
| FR-13 | AC-14 | BR-3 | — |
| FR-14 | AC-15 | — | — |

NFR-2 is also verified directly by AC-16. NFR-6 (browser support) applies to all ACs.

## 16. Change history

| Version | Date | Change | By |
| --- | --- | --- | --- |
| 1.0 | 2026-12-08 | Initial draft from samples/SHOP-142-saved-cards.docx after 3 rounds of clarification (Q1–Q11) | Requirements agent |
| 1.0 | 2026-12-08 | Approved with open questions OQ-1 to OQ-3 | Vivek Sharma |
| 1.1 | 2026-12-08 | Format migration only: moved to 01-requirements/, header table replaced by YAML front matter, source story copied to 01-requirements/source/, tools_used added (reconstructed). Requirements unchanged; approval of 1.0 carried over. | Requirements agent |
