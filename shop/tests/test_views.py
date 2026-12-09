"""IT-5: C-7 HTML views (FR-8, FR-9, FR-10, BR-5, NFR-1 unit level; DR-2 markup)."""

import html
import unittest

from shop.models import Order, OrderStatus
from shop.tests.helpers import START_TIME, parse_forms
from shop import views

NFR1_INPUTS = ["<script>alert(1)</script>", "<b>x</b>", '"><img src=x onerror=alert(1)>', "&amp;"]
RAW_MARKERS = ("<script", "<b>", "<img")


def make_order(note=None, status=OrderStatus.PLACED, order_id=7, address="12 High St",
               note_time=START_TIME):
    return Order(order_id, "cust-a", address, status, note,
                 note_time if note is not None else None, START_TIME)


def all_pages(order):
    """Every page that can show a note or address, with the order on it."""
    shipped = make_order(order.delivery_note, OrderStatus.OUT_FOR_DELIVERY,
                         address=order.delivery_address)
    return {
        "customer order": views.render_order_page(order),
        "customer list": views.render_order_list("cust-a", [order]),
        "delivery sheet": views.render_delivery_sheet([shipped]),
        "support order": views.render_support_order(order),
        "new order (re-shown)": views.render_new_order(order.delivery_address,
                                                       order.delivery_note or "", "msg"),
    }


class EscapingTest(unittest.TestCase):
    def assertEscaped(self, page, value):
        self.assertIn(html.escape(value, quote=True), page)
        for marker in RAW_MARKERS:
            self.assertNotIn(marker, page)

    def test_nfr1_br5_every_page_escapes_note(self):
        """NFR-1, BR-5, FR-10: the four inputs appear escaped, raw markup never appears."""
        for value in NFR1_INPUTS:
            for name, page in all_pages(make_order(value)).items():
                with self.subTest(value=value, page=name):
                    self.assertEscaped(page, value)

    def test_nfr1_prefilled_value_attribute_escaped(self):
        """NFR-1: the pre-filled note input cannot break out of its attribute."""
        value = '"><img src=x onerror=alert(1)>'
        page = views.render_order_page(make_order("ok"), entered_note=value, message="m")
        self.assertIn('value="&quot;&gt;&lt;img src=x onerror=alert(1)&gt;"', page)
        self.assertNotIn("<img", page)

    def test_nfr1_address_and_customer_escaped(self):
        """NFR-1: addresses and customer IDs are escaped the same way."""
        order = make_order("n", address="<b>x</b>")
        for name, page in all_pages(order).items():
            if name == "customer list":  # IF-3: the list shows ID, status and note only
                continue
            with self.subTest(page=name):
                self.assertEscaped(page, "<b>x</b>")
        self.assertEscaped(views.render_signin("<b>x</b>", "<b>x</b>"), "<b>x</b>")

    def test_esc_quotes(self):
        self.assertEqual(views.esc('<a href="x">\'&'), "&lt;a href=&quot;x&quot;&gt;&#x27;&amp;")


class ContentTest(unittest.TestCase):
    def test_fr8_fr9_no_note_shown(self):
        """FR-8, FR-9: "No note" and "—" when the order has no note."""
        order = make_order(None)
        for name, page in all_pages(order).items():
            if name.startswith("new order"):
                continue
            with self.subTest(page=name):
                self.assertIn("No note", page)
        self.assertIn("—", views.render_support_order(order))

    def test_fr8_empty_delivery_sheet(self):
        """FR-8: the empty-sheet message."""
        self.assertIn("No orders out for delivery.", views.render_delivery_sheet([]))
        self.assertNotIn("No orders out for delivery.",
                         views.render_delivery_sheet([make_order("x", OrderStatus.OUT_FOR_DELIVERY)]))

    def test_time_formatted_utc(self):
        """A-7: times are shown as YYYY-MM-DD HH:MM:SS UTC."""
        page = views.render_support_order(make_order("Leave with number 12"))
        self.assertIn("2026-12-01 09:00:00 UTC", page)

    def test_br9_utf8_meta_and_text_unchanged(self):
        """BR-9: the page declares UTF-8 and shows the text unchanged."""
        page = views.render_support_order(make_order("門の横 🚪 Côté jardin"))
        self.assertIn('<meta charset="utf-8">', page)
        self.assertIn("門の横 🚪 Côté jardin", page)


class FormsTest(unittest.TestCase):
    def test_dr2_each_note_form_sends_one_note_field(self):
        """DR-2, FR-4: Save and Clear are separate forms, each with exactly one field, note."""
        page = views.render_order_page(make_order("Side gate is open"))
        note_forms = [f for f in parse_forms(page) if f["action"] == "/orders/7/note"]
        self.assertEqual(len(note_forms), 2)
        for form in note_forms:
            self.assertEqual(form["method"], "post")
            self.assertEqual([name for name, _ in form["fields"]], ["note"])
        save, clear = note_forms
        self.assertEqual(save["fields"], [("note", "Side gate is open")])
        self.assertEqual(clear["fields"], [("note", "")])

    def test_no_maxlength_on_note_input(self):
        """DD-8: the server is the only length authority."""
        self.assertNotIn("maxlength", views.render_order_page(make_order("x")))
        self.assertNotIn("maxlength", views.render_new_order())

    def test_br6_non_placed_page_has_no_form(self):
        """BR-6: once not Placed, the page shows the locked message and no note form."""
        for status in (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED,
                       OrderStatus.CANCELLED):
            with self.subTest(status=status):
                page = views.render_order_page(make_order("Side gate", status))
                self.assertEqual(parse_forms(page), [])
                self.assertIn("The delivery note can no longer be changed because the order is "
                              f"{status.label}.", page)

    def test_br7_support_and_sheet_have_no_post_form(self):
        """BR-7, AC-10: support and delivery sheet pages offer no way to change anything."""
        order = make_order("Leave with number 12")
        pages = [views.render_support_order(order), views.render_support_list([order]),
                 views.render_delivery_sheet([make_order("x", OrderStatus.OUT_FOR_DELIVERY)])]
        for page in pages:
            self.assertNotIn('method="post"', page)
            self.assertNotIn("/note", page)


if __name__ == "__main__":
    unittest.main()
