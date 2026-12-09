"""IT-11: one test per acceptance criterion AC-1 to AC-12, through the WSGI app.

Each test follows its AC's Given/When/Then over a temporary database and a
FakeClock. Status changes go through IF-7 (/dispatch), so FR-11 is exercised;
stored state is read back through the service.
"""

import html
import unittest

from shop.models import OrderStatus
from shop.tests.helpers import START_TIME, AppTestCase, call, customer_cookie, parse_forms

A = customer_cookie("cust-a")
B = customer_cookie("cust-b")
MIXED_250 = ("門の横🚪" * 50) + ("a" * 50)  # 250 code points
CSP_MARKER = "default-src 'none'"


class AcceptanceTest(AppTestCase):
    # Steps -------------------------------------------------------------------

    def place(self, note=None, cookie=A, address="12 High St"):
        form = {"delivery_address": address}
        if note is not None:
            form["note"] = note
        return call(self.app, "POST", "/orders", form, cookie=cookie)

    def place_ok(self, note=None, cookie=A, address="12 High St"):
        result = self.place(note, cookie, address)
        self.assertEqual(result.status, 303, result.body)
        return int(result.header("Location").rsplit("/", 1)[1])

    def save_note(self, order_id, note, cookie=A):
        return call(self.app, "POST", f"/orders/{order_id}/note", {"note": note}, cookie=cookie)

    def dispatch(self, order_id, status):
        result = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                      {"status": status.value})
        self.assertEqual(result.status, 303)

    def stored(self, order_id):
        return self.service.get_order(order_id)

    def three_views(self, order_id):
        """Customer view, support view and delivery sheet (after dispatch) for one order."""
        customer = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        support = call(self.app, "GET", f"/support/orders/{order_id}")
        self.dispatch(order_id, OrderStatus.OUT_FOR_DELIVERY)
        sheet = call(self.app, "GET", "/delivery-sheet")
        return {"customer view": customer, "support view": support, "delivery sheet": sheet}

    # Acceptance criteria -------------------------------------------------------

    def test_ac1_place_with_note(self):
        """AC-1 (FR-1, FR-2, FR-7): placed with the note; note time equals placement time."""
        order_id = self.place_ok("Side gate is open")
        order = self.stored(order_id)
        self.assertEqual(order.status, OrderStatus.PLACED)
        self.assertEqual(order.customer_id, "cust-a")
        self.assertEqual(order.delivery_address, "12 High St")
        self.assertEqual(order.delivery_note, "Side gate is open")
        self.assertEqual(order.created_at, START_TIME)
        self.assertEqual(order.delivery_note_updated_at, order.created_at)

    def test_ac2_place_without_note(self):
        """AC-2 (FR-2, FR-7): no field, empty or spaces → no note and no time."""
        for note in (None, "", "   "):
            with self.subTest(note=note):
                order = self.stored(self.place_ok(note))
                self.assertEqual(order.status, OrderStatus.PLACED)
                self.assertIsNone(order.delivery_note)
                self.assertIsNone(order.delivery_note_updated_at)

    def test_ac3_length_limit(self):
        """AC-3 (FR-3, BR-3, NFR-7): 250 accepted unchanged; 251 rejected and nothing saved."""
        with self.subTest("placement, 250"):
            order_id = self.place_ok(MIXED_250)
            self.assertEqual(self.stored(order_id).delivery_note, MIXED_250)
        with self.subTest("placement, 251"):
            count = len(self.service.list_orders())
            result = self.place("x" * 251)
            self.assertEqual(result.status, 400)
            self.assertIn("at most 250 characters (you entered 251)", result.body)
            self.assertEqual(len(self.service.list_orders()), count)
        with self.subTest("update, 250 and 251"):
            order_id = self.place_ok("Side gate")
            self.assertEqual(self.save_note(order_id, MIXED_250).status, 303)
            self.assertEqual(self.stored(order_id).delivery_note, MIXED_250)
            before = self.stored(order_id)
            self.clock.advance(60)
            result = self.save_note(order_id, MIXED_250 + "x")
            self.assertEqual(result.status, 400)
            self.assertIn("at most 250 characters (you entered 251)", result.body)
            self.assertEqual(self.stored(order_id), before)

    def test_ac4_whitespace_trimmed(self):
        """AC-4 (FR-3, BR-2)."""
        order_id = self.place_ok()
        self.assertEqual(self.save_note(order_id, "  Leave with number 12  ").status, 303)
        self.assertEqual(self.stored(order_id).delivery_note, "Leave with number 12")

    def test_ac5_control_chars_rejected(self):
        """AC-5 (FR-3, BR-4, NFR-7): line break or tab → 400; note still "Side gate"."""
        order_id = self.place_ok("Side gate")
        for note in ("Side\ngate", "Side\tgate", "Side\r\ngate"):
            with self.subTest(note=repr(note)):
                result = self.save_note(order_id, note)
                self.assertEqual(result.status, 400)
                self.assertIn("must be a single line of text without line breaks, tabs or "
                              "other control characters.", result.body)
                self.assertEqual(self.stored(order_id).delivery_note, "Side gate")

    def test_ac6_view_change_clear(self):
        """AC-6 (FR-4, FR-7, DR-2): view, change, then clear with the rendered Clear form."""
        order_id = self.place_ok("Side gate is open")
        page = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        self.assertEqual(page.status, 200)
        self.assertIn("Side gate is open", page.body)
        first_time = self.stored(order_id).delivery_note_updated_at

        self.clock.advance(60)
        self.assertEqual(self.save_note(order_id, "Leave with number 12").status, 303)
        changed = self.stored(order_id)
        self.assertEqual(changed.delivery_note, "Leave with number 12")
        self.assertGreater(changed.delivery_note_updated_at, first_time)

        self.clock.advance(60)
        page = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        clear = [f for f in parse_forms(page.body)
                 if f["action"] == f"/orders/{order_id}/note"][1]
        result = call(self.app, "POST", clear["action"], clear["fields"], cookie=A)
        self.assertEqual(result.status, 303)
        cleared = self.stored(order_id)
        self.assertIsNone(cleared.delivery_note)
        self.assertGreater(cleared.delivery_note_updated_at, changed.delivery_note_updated_at)

    def test_ac7_locked_after_out_for_delivery(self):
        """AC-7 (FR-5, FR-11, BR-6, DR-1): change, clear or an invalid note → 409, unchanged."""
        for status in (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED,
                       OrderStatus.CANCELLED):
            with self.subTest(status=status.label):
                order_id = self.place_ok("Side gate is open")
                self.dispatch(order_id, status)
                before = self.stored(order_id)
                self.clock.advance(60)
                for note in ("Leave with number 12", "", "x" * 251):
                    result = self.save_note(order_id, note)
                    self.assertEqual(result.status, 409)
                    self.assertIn("The delivery note can no longer be changed because the "
                                  f"order is {status.label}.", result.body)
                    self.assertEqual(parse_forms(result.body), [])
                after = self.stored(order_id)
                self.assertEqual(after.delivery_note, "Side gate is open")
                self.assertEqual(after.delivery_note_updated_at, before.delivery_note_updated_at)
                page = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
                self.assertEqual(parse_forms(page.body), [])

    def test_ac8_only_owner(self):
        """AC-8 (FR-6, BR-7, DR-1): customer B gets 403 with no details; nothing changes."""
        order_id = self.place_ok("Side gate is open")
        before = self.stored(order_id)
        self.clock.advance(60)
        for note in ("Leave with number 12", "", "x" * 251):
            with self.subTest(note=note[:12]):
                result = self.save_note(order_id, note, cookie=B)
                self.assertEqual(result.status, 403)
                for detail in ("Side gate is open", "12 High St", "Placed"):
                    self.assertNotIn(detail, result.body)
        self.assertEqual(self.stored(order_id), before)
        view = call(self.app, "GET", f"/orders/{order_id}", cookie=B)
        self.assertEqual(view.status, 403)
        self.assertNotIn("Side gate is open", view.body)

    def test_ac9_delivery_sheet(self):
        """AC-9 (FR-8, FR-11): only Out for delivery orders, with "No note"; empty message."""
        empty = call(self.app, "GET", "/delivery-sheet")
        self.assertIn("No orders out for delivery.", empty.body)
        one = self.place_ok("Side gate is open", address="1 First St")
        two = self.place_ok(None, address="2 Second St")
        three = self.place_ok("Ring twice", address="3 Third St")
        self.dispatch(one, OrderStatus.OUT_FOR_DELIVERY)
        self.dispatch(two, OrderStatus.OUT_FOR_DELIVERY)
        sheet = call(self.app, "GET", "/delivery-sheet").body
        self.assertIn(f"<td>{one}</td><td>1 First St</td><td>Side gate is open</td>", sheet)
        self.assertIn(f"<td>{two}</td><td>2 Second St</td><td>No note</td>", sheet)
        self.assertNotIn("Ring twice", sheet)
        self.assertNotIn("3 Third St", sheet)
        self.assertNotIn(f"<td>{three}</td>", sheet)
        self.assertNotIn("No orders out for delivery.", sheet)
        self.assertLess(sheet.index(f"<td>{one}</td>"), sheet.index(f"<td>{two}</td>"))
        self.dispatch(one, OrderStatus.DELIVERED)
        self.dispatch(two, OrderStatus.CANCELLED)
        self.assertIn("No orders out for delivery.", call(self.app, "GET", "/delivery-sheet").body)

    def test_ac10_support_view_read_only(self):
        """AC-10 (FR-9, BR-7): every field shown, including the time; no way to change it."""
        order_id = self.place_ok("Side gate")
        self.clock.advance(3600)
        self.assertEqual(self.save_note(order_id, "Leave with number 12").status, 303)
        page = call(self.app, "GET", f"/support/orders/{order_id}")
        self.assertEqual(page.status, 200)
        for text in (f"<dd>{order_id}</dd>", "<dd>Placed</dd>", "<dd>12 High St</dd>",
                     "<dd>Leave with number 12</dd>", "<dd>2026-12-01 10:00:00 UTC</dd>"):
            self.assertIn(text, page.body)
        self.assertNotIn('method="post"', page.body)
        self.assertNotIn("/note", page.body)
        self.assertEqual([f for f in parse_forms(page.body) if f["method"] == "post"], [])

    def test_ac11_markup_shown_as_text(self):
        """AC-11 (FR-10, FR-3, NFR-1): stored exactly; shown escaped on all three views."""
        note = '<script>alert(1)</script> & "gate"'
        order_id = self.place_ok()
        self.assertEqual(self.save_note(order_id, note).status, 303)
        self.assertEqual(self.stored(order_id).delivery_note, note)
        escaped = html.escape(note, quote=True)
        self.assertEqual(escaped, "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;gate&quot;")
        for name, result in self.three_views(order_id).items():
            with self.subTest(view=name):
                self.assertEqual(result.status, 200)
                self.assertIn(escaped, result.body)
                self.assertNotIn("<script", result.body)
                self.assertIn(CSP_MARKER, result.header("Content-Security-Policy"))

    def test_ac12_any_language(self):
        """AC-12 (FR-3, FR-4, BR-9): stored identically and shown unchanged on every view."""
        note = "門の横 🚪 Côté jardin"
        order_id = self.place_ok()
        self.assertEqual(self.save_note(order_id, note).status, 303)
        self.assertEqual(self.stored(order_id).delivery_note, note)
        for name, result in self.three_views(order_id).items():
            with self.subTest(view=name):
                self.assertIn(note, result.body)


if __name__ == "__main__":
    unittest.main()
