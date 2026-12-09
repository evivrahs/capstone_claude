"""IT-7 to IT-9: C-6 web app routes IF-1 to IF-7 (DR-1 to DR-4, DD-13)."""

import unittest
from unittest import mock

from shop.models import OrderStatus
from shop.tests.helpers import AppTestCase, call, customer_cookie, parse_forms
from shop.web import create_app

A = customer_cookie("cust-a")
B = customer_cookie("cust-b")
TOO_LONG = "x" * 251


class WebTestCase(AppTestCase):
    def place(self, note="Side gate is open", cookie=A, address="12 High St"):
        result = call(self.app, "POST", "/orders",
                      {"delivery_address": address, "note": note}, cookie=cookie)
        self.assertEqual(result.status, 303, result.body)
        return int(result.header("Location").rsplit("/", 1)[1])

    def dispatch(self, order_id, status):
        result = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                      {"status": status.value})
        self.assertEqual(result.status, 303)

    def stored(self, order_id):
        return self.service.get_order(order_id)


class SignInTest(WebTestCase):
    def test_signin_form_shows_current_customer(self):
        """IF-1."""
        self.assertIn("Not signed in.", call(self.app, "GET", "/signin").body)
        self.assertIn("cust-a", call(self.app, "GET", "/signin", cookie=A).body)

    def test_signin_sets_cookie_and_redirects(self):
        """IF-1, DD-3."""
        result = call(self.app, "POST", "/signin", {"customer_id": " cust-a "})
        self.assertEqual(result.status, 303)
        self.assertEqual(result.header("Location"), "/orders")
        self.assertEqual(result.header("Set-Cookie"),
                         "shop_customer=cust-a; Path=/; HttpOnly; SameSite=Lax")

    def test_dr3_signin_bad_id_400_no_cookie(self):
        """DR-3, A-1: a bad customer ID gives 400, the A-1 message and no cookie."""
        for bad in ("", "a" * 65, "a;b", "cust a", "cüst"):
            with self.subTest(customer_id=bad):
                result = call(self.app, "POST", "/signin", {"customer_id": bad})
                self.assertEqual(result.status, 400)
                self.assertIsNone(result.header("Set-Cookie"))
                self.assertIn("Customer ID must be 1–64 letters, digits, &#x27;-&#x27; or "
                              "&#x27;_&#x27;.", result.body)

    def test_dr3_customer_route_without_valid_cookie_redirects(self):
        """DR-3, BR-7: no cookie or an invalid one counts as signed out."""
        for cookie in (None, "shop_customer=", "shop_customer=" + "a" * 65,
                       'shop_customer="cust-a"', "other=1"):
            for method, path in (("GET", "/orders"), ("GET", "/orders/new"),
                                 ("GET", "/orders/1"), ("POST", "/orders"),
                                 ("POST", "/orders/1/note")):
                with self.subTest(cookie=cookie, path=path, method=method):
                    form = {"note": "x"} if method == "POST" else None
                    result = call(self.app, method, path, form, cookie=cookie)
                    self.assertEqual(result.status, 303)
                    self.assertEqual(result.header("Location"), "/signin")
        self.assertEqual(self.service.list_orders(), [])

    def test_signout_clears_cookie(self):
        """IF-1."""
        result = call(self.app, "POST", "/signout", {}, cookie=A)
        self.assertEqual(result.status, 303)
        self.assertEqual(result.header("Location"), "/signin")
        self.assertIn("Max-Age=0", result.header("Set-Cookie"))


class RequestHandlingTest(WebTestCase):
    def test_body_over_16kb_is_413(self):
        result = call(self.app, "POST", "/orders", cookie=A,
                      body=b"note=" + b"x" * (17 * 1024))
        self.assertEqual(result.status, 413)
        self.assertEqual(self.service.list_orders(), [])

    def test_invalid_utf8_is_400(self):
        """BR-9: the form must be UTF-8, raw or percent-encoded."""
        for body in (b"delivery_address=a&note=\xff\xfe", b"delivery_address=a&note=%FF%FE"):
            with self.subTest(body=body):
                result = call(self.app, "POST", "/orders", cookie=A, body=body)
                self.assertEqual(result.status, 400)
        self.assertEqual(self.service.list_orders(), [])

    def test_duplicate_note_field_is_400(self):
        order_id = self.place()
        result = call(self.app, "POST", f"/orders/{order_id}/note",
                      [("note", "a"), ("note", "")], cookie=A)
        self.assertEqual(result.status, 400)
        self.assertEqual(self.stored(order_id).delivery_note, "Side gate is open")

    def test_bad_order_ids_are_404(self):
        for path in ("/orders/abc", "/orders/99999999999999999999", "/orders/-1",
                     "/support/orders/abc", "/nowhere"):
            with self.subTest(path=path):
                self.assertEqual(call(self.app, "GET", path, cookie=A).status, 404)

    def test_security_headers_on_every_response(self):
        """DD-6: CSP, nosniff and Referrer-Policy on 200, 303, 404 and 500."""

        class Broken:
            def __getattr__(self, name):
                raise RuntimeError("boom")

        broken_app = create_app(Broken())
        with self.assertLogs("shop", "ERROR"):
            server_error = call(broken_app, "GET", "/delivery-sheet")
        responses = {
            200: call(self.app, "GET", "/signin"),
            303: call(self.app, "POST", "/signout", {}),
            404: call(self.app, "GET", "/nowhere"),
            500: server_error,
        }
        for status, result in responses.items():
            with self.subTest(status=status):
                self.assertEqual(result.status, status)
                self.assertIn("default-src 'none'", result.header("Content-Security-Policy"))
                self.assertEqual(result.header("X-Content-Type-Options"), "nosniff")
                self.assertEqual(result.header("Referrer-Policy"), "same-origin")
                self.assertEqual(result.header("Content-Type"), "text/html; charset=utf-8")
        self.assertIn("Something went wrong. Please try again.", server_error.body)
        self.assertNotIn("boom", server_error.body)

    def test_dr4_foreign_origin_rejected(self):
        """DR-4: a POST from another site is refused, including cookie-less routes."""
        order_id = self.place()
        for path, form in ((f"/dispatch/orders/{order_id}/status", {"status": "delivered"}),
                           ("/signin", {"customer_id": "cust-b"}),
                           (f"/orders/{order_id}/note", {"note": "evil"})):
            with self.subTest(path=path):
                result = call(self.app, "POST", path, form, cookie=A,
                              headers={"HTTP_ORIGIN": "http://evil.example"})
                self.assertEqual(result.status, 403)
                self.assertIn("Cross-site request rejected.", result.body)
                self.assertIsNone(result.header("Set-Cookie"))
        stored = self.stored(order_id)
        self.assertEqual(stored.status, OrderStatus.PLACED)
        self.assertEqual(stored.delivery_note, "Side gate is open")

    def test_dr4_same_origin_allowed(self):
        result = call(self.app, "POST", "/signin", {"customer_id": "cust-a"},
                      headers={"HTTP_ORIGIN": "http://127.0.0.1:8000"})
        self.assertEqual(result.status, 303)

    def test_dr4_foreign_referer_rejected(self):
        result = call(self.app, "POST", "/signin", {"customer_id": "cust-a"}, origin=None,
                      headers={"HTTP_REFERER": "http://evil.example/page"})
        self.assertEqual(result.status, 403)
        same = call(self.app, "POST", "/signin", {"customer_id": "cust-a"}, origin=None,
                    headers={"HTTP_REFERER": "http://127.0.0.1:8000/signin"})
        self.assertEqual(same.status, 303)

    def test_dr4_no_origin_allowed(self):
        result = call(self.app, "POST", "/signin", {"customer_id": "cust-a"}, origin=None)
        self.assertEqual(result.status, 303)

    def test_dr4_null_origin_rejected(self):
        """DR-4, CR-1: "Origin: null" (sandboxed frame, data: page) is refused with 403."""
        order_id = self.place()
        for path, form in ((f"/dispatch/orders/{order_id}/status", {"status": "delivered"}),
                           ("/signin", {"customer_id": "cust-b"}),
                           (f"/orders/{order_id}/note", {"note": "evil"})):
            with self.subTest(path=path):
                result = call(self.app, "POST", path, form, cookie=A, origin="null")
                self.assertEqual(result.status, 403)
                self.assertIn("Cross-site request rejected.", result.body)
                self.assertIsNone(result.header("Set-Cookie"))
        stored = self.stored(order_id)
        self.assertEqual(stored.status, OrderStatus.PLACED)
        self.assertEqual(stored.delivery_note, "Side gate is open")

    def test_cr1_referrer_policy_keeps_same_origin_posts_working(self):
        """DR-4, CR-1: the Referrer-Policy sent is not no-referrer, and every POST
        route accepts the browser's same-origin Origin header."""
        page = call(self.app, "GET", "/signin")
        self.assertNotEqual(page.header("Referrer-Policy"), "no-referrer")
        signin = call(self.app, "POST", "/signin", {"customer_id": "cust-a"},
                      origin="http://127.0.0.1:8000")
        self.assertEqual(signin.status, 303)
        order_id = self.place()
        note = call(self.app, "POST", f"/orders/{order_id}/note", {"note": "Ring twice"},
                    cookie=A, origin="http://127.0.0.1:8000")
        self.assertEqual(note.status, 303)
        status = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                      {"status": "delivered"}, origin="http://127.0.0.1:8000")
        self.assertEqual(status.status, 303)
        self.assertEqual(self.stored(order_id).delivery_note, "Ring twice")
        self.assertEqual(self.stored(order_id).status, OrderStatus.DELIVERED)


class CustomerRoutesTest(WebTestCase):
    def test_fr2_place_order_and_view(self):
        """FR-2, FR-4, IF-2, IF-3: place, then see it in the list and on its page."""
        self.assertEqual(call(self.app, "GET", "/orders/new", cookie=A).status, 200)
        order_id = self.place()
        listing = call(self.app, "GET", "/orders", cookie=A)
        self.assertEqual(listing.status, 200)
        self.assertIn(f'href="/orders/{order_id}"', listing.body)
        page = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        self.assertEqual(page.status, 200)
        self.assertIn("Side gate is open", page.body)
        self.assertIn("12 High St", page.body)
        self.assertNotIn(f'href="/orders/{order_id}"',
                         call(self.app, "GET", "/orders", cookie=B).body)

    def test_fr3_place_invalid_note_400_reshown_escaped(self):
        """FR-3, AC-3, NFR-1: 400, entered values re-shown escaped, no order created."""
        note = "<b>x</b>" + "y" * 250
        result = call(self.app, "POST", "/orders",
                      {"delivery_address": "<i>12</i>", "note": note}, cookie=A)
        self.assertEqual(result.status, 400)
        self.assertIn("(you entered 258)", result.body)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", result.body)
        self.assertIn("&lt;i&gt;12&lt;/i&gt;", result.body)
        self.assertNotIn("<b>x", result.body)
        self.assertEqual(self.service.list_orders(), [])

    def test_place_invalid_address_400(self):
        """A-2."""
        result = call(self.app, "POST", "/orders", {"delivery_address": " ", "note": ""},
                      cookie=A)
        self.assertEqual(result.status, 400)
        self.assertIn("Please enter a delivery address.", result.body)
        self.assertEqual(self.service.list_orders(), [])

    def test_fr6_view_other_customers_order_403_no_details(self):
        """FR-6, BR-7, IF-3: 403 with no order details."""
        order_id = self.place()
        result = call(self.app, "GET", f"/orders/{order_id}", cookie=B)
        self.assertEqual(result.status, 403)
        for detail in ("Side gate is open", "12 High St", "Placed"):
            self.assertNotIn(detail, result.body)
        self.assertEqual(call(self.app, "GET", "/orders/999", cookie=A).status, 404)

    def test_fr4_change_note_redirects(self):
        """FR-4, IF-4."""
        order_id = self.place()
        result = call(self.app, "POST", f"/orders/{order_id}/note",
                      {"note": "Leave with number 12"}, cookie=A)
        self.assertEqual(result.status, 303)
        self.assertEqual(result.header("Location"), f"/orders/{order_id}")
        self.assertEqual(self.stored(order_id).delivery_note, "Leave with number 12")

    def test_dr1_non_owner_invalid_note_403_no_details(self):
        """DR-1, AC-8, BR-7: a non-owner posting an invalid note gets 403, not 400."""
        order_id = self.place()
        result = call(self.app, "POST", f"/orders/{order_id}/note", {"note": TOO_LONG},
                      cookie=B)
        self.assertEqual(result.status, 403)
        for detail in ("Side gate is open", "12 High St", "Placed", "250"):
            self.assertNotIn(detail, result.body)

    def test_dr1_locked_invalid_note_409(self):
        """DR-1, AC-7, BR-6: an invalid note on an Out for delivery order gets 409."""
        order_id = self.place()
        self.dispatch(order_id, OrderStatus.OUT_FOR_DELIVERY)
        result = call(self.app, "POST", f"/orders/{order_id}/note", {"note": TOO_LONG},
                      cookie=A)
        self.assertEqual(result.status, 409)
        self.assertIn("can no longer be changed because the order is Out for delivery.",
                      result.body)
        self.assertEqual(parse_forms(result.body), [])

    def test_dr1_unknown_order_invalid_note_404(self):
        """DR-1: an unknown order with an invalid note gets 404."""
        result = call(self.app, "POST", "/orders/999/note", {"note": TOO_LONG}, cookie=A)
        self.assertEqual(result.status, 404)
        self.assertIn("Order not found.", result.body)

    def test_dr2_clear_posts_rendered_form_fields(self):
        """DR-2, AC-6, FR-4: post exactly what the rendered Clear form sends."""
        order_id = self.place()
        page = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        note_forms = [f for f in parse_forms(page.body)
                      if f["action"] == f"/orders/{order_id}/note"]
        clear = note_forms[1]
        self.assertEqual(clear["fields"], [("note", "")])
        result = call(self.app, clear["method"].upper(), clear["action"], clear["fields"],
                      cookie=A)
        self.assertEqual(result.status, 303)
        self.assertIsNone(self.stored(order_id).delivery_note)

    def test_update_invalid_note_400_reshows_page(self):
        """FR-3, NFR-7: 400 re-shows the page with the entered value and the message."""
        order_id = self.place()
        result = call(self.app, "POST", f"/orders/{order_id}/note", {"note": "Side\ngate"},
                      cookie=A)
        self.assertEqual(result.status, 400)
        self.assertIn("single line of text without line breaks", result.body)
        self.assertIn('value="Side\ngate"', result.body)
        self.assertEqual(self.stored(order_id).delivery_note, "Side gate is open")


class ReadOnlyAndDispatchRoutesTest(WebTestCase):
    def test_fr8_delivery_sheet_lists_only_out_for_delivery(self):
        """FR-8, IF-5."""
        self.assertIn("No orders out for delivery.",
                      call(self.app, "GET", "/delivery-sheet").body)
        shipped = self.place("Side gate is open", address="1 Out St")
        self.place("Ring twice", address="3 Home Rd")
        self.dispatch(shipped, OrderStatus.OUT_FOR_DELIVERY)
        sheet = call(self.app, "GET", "/delivery-sheet")
        self.assertEqual(sheet.status, 200)
        self.assertIn("1 Out St", sheet.body)
        self.assertIn("Side gate is open", sheet.body)
        self.assertNotIn("Ring twice", sheet.body)
        self.assertNotIn("3 Home Rd", sheet.body)

    def test_fr9_support_view_and_404(self):
        """FR-9, IF-6: support sees every field; lookup redirects; unknown → 404."""
        order_id = self.place()
        listing = call(self.app, "GET", "/support/orders")
        self.assertIn(f'href="/support/orders/{order_id}"', listing.body)
        page = call(self.app, "GET", f"/support/orders/{order_id}")
        self.assertEqual(page.status, 200)
        for text in (str(order_id), "Placed", "12 High St", "Side gate is open",
                     "2026-12-01 09:00:00 UTC"):
            self.assertIn(text, page.body)
        lookup = call(self.app, "GET", f"/support/orders?order_id={order_id}")
        self.assertEqual(lookup.status, 303)
        self.assertEqual(lookup.header("Location"), f"/support/orders/{order_id}")
        self.assertEqual(call(self.app, "GET", "/support/orders?order_id=abc").status, 400)
        missing = call(self.app, "GET", "/support/orders/999")
        self.assertEqual(missing.status, 404)
        self.assertIn("Order not found.", missing.body)

    def test_fr11_dispatch_changes_status(self):
        """FR-11, IF-7: dispatch → 303, and the sheet reflects it."""
        order_id = self.place()
        self.assertIn(f"/dispatch/orders/{order_id}/status",
                      call(self.app, "GET", "/dispatch").body)
        result = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                      {"status": "out_for_delivery"})
        self.assertEqual(result.status, 303)
        self.assertEqual(result.header("Location"), "/dispatch")
        self.assertIn("Side gate is open", call(self.app, "GET", "/delivery-sheet").body)

    def test_fr11_dispatch_errors(self):
        """IF-7: unknown status → 400 (service not called); unknown order → 404."""
        order_id = self.place()
        with mock.patch.object(self.service, "set_status") as set_status:
            for status in ("lost", "", "PLACED"):
                result = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                              {"status": status})
                self.assertEqual(result.status, 400)
            set_status.assert_not_called()
        missing = call(self.app, "POST", "/dispatch/orders/999/status",
                       {"status": "delivered"})
        self.assertEqual(missing.status, 404)

    def test_br7_read_only_routes_have_no_write_route(self):
        """BR-7: support and the delivery sheet cannot be posted to."""
        order_id = self.place()
        for path in (f"/support/orders/{order_id}", "/delivery-sheet",
                     f"/support/orders/{order_id}/note", "/delivery-sheet/note"):
            with self.subTest(path=path):
                result = call(self.app, "POST", path, {"note": "changed"})
                self.assertIn(result.status, (404, 405))
        self.assertEqual(self.stored(order_id).delivery_note, "Side gate is open")


if __name__ == "__main__":
    unittest.main()
