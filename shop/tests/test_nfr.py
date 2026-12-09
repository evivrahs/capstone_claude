"""IT-12: non-functional requirements NFR-1 to NFR-5 (DR-6)."""

import contextlib
import html
import io
import logging
import re
import socket
import time
import unittest
from pathlib import Path
from unittest import mock

from shop.models import OrderStatus
from shop.tests.helpers import AppTestCase, call, customer_cookie
from shop.web import create_app

A = customer_cookie("cust-a")
B = customer_cookie("cust-b")
NFR1_INPUTS = ["<script>alert(1)</script>", "<b>x</b>", '"><img src=x onerror=alert(1)>', "&amp;"]
NFR5_INPUTS = ["Côté jardin", "門の横", "🚪 side door"]
RAW_MARKERS = ("<script", "<b>", "<img")
PACKAGE = Path(__file__).resolve().parent.parent


class NfrTestCase(AppTestCase):
    def place_ok(self, note=None, cookie=A, address="12 High St"):
        form = {"delivery_address": address}
        if note is not None:
            form["note"] = note
        result = call(self.app, "POST", "/orders", form, cookie=cookie)
        self.assertEqual(result.status, 303, result.body)
        return int(result.header("Location").rsplit("/", 1)[1])

    def save_note(self, order_id, note, cookie=A):
        return call(self.app, "POST", f"/orders/{order_id}/note", {"note": note}, cookie=cookie)

    def dispatch(self, order_id, status):
        result = call(self.app, "POST", f"/dispatch/orders/{order_id}/status",
                      {"status": status.value})
        self.assertEqual(result.status, 303)

    def three_views(self, order_id):
        customer = call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        support = call(self.app, "GET", f"/support/orders/{order_id}")
        self.dispatch(order_id, OrderStatus.OUT_FOR_DELIVERY)
        sheet = call(self.app, "GET", "/delivery-sheet")
        return {"customer view": customer, "support view": support, "delivery sheet": sheet}

    def full_flow(self, note, address):
        """Sign in, place, change the note, dispatch, sheet, support view and lists."""
        self.assertEqual(call(self.app, "POST", "/signin", {"customer_id": "cust-a"}).status, 303)
        order_id = self.place_ok(note, address=address)
        self.assertEqual(self.save_note(order_id, note + " again").status, 303)
        call(self.app, "GET", "/orders", cookie=A)
        call(self.app, "GET", f"/orders/{order_id}", cookie=A)
        call(self.app, "GET", "/support/orders")
        call(self.app, "GET", f"/support/orders/{order_id}")
        call(self.app, "GET", "/dispatch")
        self.dispatch(order_id, OrderStatus.OUT_FOR_DELIVERY)
        self.assertIn(note, call(self.app, "GET", "/delivery-sheet").body)
        return order_id


class Nfr1EscapingTest(NfrTestCase):
    def test_nfr1_inputs_literal_on_all_views(self):
        """NFR-1, FR-10, AC-11: each input is escaped on all three views, under a no-script CSP."""
        for value in NFR1_INPUTS:
            order_id = self.place_ok()
            self.assertEqual(self.save_note(order_id, value).status, 303)
            self.assertEqual(self.service.get_order(order_id).delivery_note, value)
            for name, result in self.three_views(order_id).items():
                with self.subTest(value=value, view=name):
                    self.assertIn(html.escape(value, quote=True), result.body)
                    for marker in RAW_MARKERS:
                        self.assertNotIn(marker, result.body)
                    self.assertIn("default-src 'none'",
                                  result.header("Content-Security-Policy"))


class Nfr2NoNetworkTest(NfrTestCase):
    def test_nfr2_full_flow_makes_no_outbound_connection(self):
        """NFR-2: the full in-process flow runs with all outbound connections failing."""
        refused = OSError("outbound network call attempted")
        with mock.patch.object(socket.socket, "connect", side_effect=refused) as connect, \
                mock.patch.object(socket.socket, "connect_ex", side_effect=refused) as connect_ex, \
                mock.patch("socket.create_connection", side_effect=refused) as create:
            self.full_flow("Side gate is open", "12 High St")
        connect.assert_not_called()
        connect_ex.assert_not_called()
        create.assert_not_called()

    def test_nfr2_no_network_client_imports(self):
        """NFR-2: no module in shop/ imports an HTTP, mail or FTP client."""
        banned = re.compile(r"^\s*(import|from)\s+(urllib\.request|http\.client|smtplib|ftplib)\b"
                            r"|^\s*from\s+urllib\s+import\s+.*\brequest\b"
                            r"|^\s*from\s+http\s+import\s+.*\bclient\b", re.MULTILINE)
        checked = 0
        for path in PACKAGE.rglob("*.py"):
            if path.parent.name == "tests":
                continue  # tests are not the feature (smoke scripts may use urllib)
            with self.subTest(file=path.name):
                self.assertIsNone(banned.search(path.read_text(encoding="utf-8")))
            checked += 1
        self.assertGreaterEqual(checked, 9)


class Nfr3LoggingTest(NfrTestCase):
    def test_nfr3_no_note_or_address_text_in_logs(self):
        """NFR-3, DD-11: full flow, every rejection type and a 500; no note or address text logged."""
        note = "Neighbour-Zebra-4417 has the key"
        address = "Flat 9 Quokka-Lane-5523"
        logger = logging.getLogger("shop")
        records = io.StringIO()
        handler = logging.StreamHandler(records)
        handler.setLevel(logging.DEBUG)
        old_level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        self.addCleanup(logger.removeHandler, handler)
        self.addCleanup(logger.setLevel, old_level)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            order_id = self.full_flow(note, address)
            other = self.place_ok(note + " placed", address=address)
            # 400 at placement (BR-3) and on update (BR-4), with the secret text in them
            self.assertEqual(self.place(note + "x" * 250, address).status, 400)
            self.assertEqual(self.save_note(other, note + "\n" + note).status, 400)
            self.assertEqual(self.place(note, "\n" + address + "\x00").status, 400)  # A-2
            self.assertEqual(self.save_note(other, note, cookie=B).status, 403)       # BR-7
            self.assertEqual(self.save_note(999, note).status, 404)                   # not found
            self.assertEqual(self.save_note(order_id, note).status, 409)              # BR-6
            self.assertEqual(call(self.app, "POST", f"/orders/{other}/note",
                                  [("note", note), ("note", note)], cookie=A).status, 400)
            self.assertEqual(call(self.app, "POST", "/signin", {"customer_id": note}).status, 400)
            self.assertEqual(call(self.app, "POST", f"/orders/{other}/note", {"note": note},
                                  cookie=A, headers={"HTTP_ORIGIN": "http://evil"}).status, 403)
            broken = create_app(_ExplodingService(note))
            self.assertEqual(call(broken, "POST", "/orders",
                                  {"delivery_address": address, "note": note},
                                  cookie=A).status, 500)
        handler.flush()
        captured = records.getvalue() + stderr.getvalue()
        self.assertIn("rule=BR-3", captured)  # the log did run, at DEBUG
        self.assertIn("unhandled error type=RuntimeError", captured)
        for secret in ("Zebra", "Quokka", "has the key"):
            self.assertNotIn(secret, captured)

    def place(self, note, address):
        return call(self.app, "POST", "/orders", {"delivery_address": address, "note": note},
                    cookie=A)


class _ExplodingService:
    """A service whose every call fails with a message that holds no request data."""

    def __init__(self, note):
        self._note = note  # kept but never put in the exception

    def place_order(self, *args):
        raise RuntimeError("database is locked")


class Nfr4PerformanceTest(NfrTestCase):
    RUNS = 5

    def test_nfr4_note_save_and_500_order_sheet(self):
        """NFR-4, DR-6: best of 5 runs, note save < 200 ms, 500-order sheet < 1 s.

        The temporary database is under %TEMP% (outside the OneDrive folder).
        """
        with self.store._conn:  # seed in one transaction to keep the set-up quick
            self.store._conn.executemany(
                "INSERT INTO orders (customer_id, delivery_address, status, delivery_note,"
                " delivery_note_updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(f"cust-{i % 20}", f"{i} Long Street, Some Town", "out_for_delivery",
                  f"Note {i}: side gate <b>&</b> 門の横 🚪", "2026-12-01T09:00:00.000000Z",
                  "2026-12-01T09:00:00.000000Z") for i in range(500)])
        self.assertEqual(len(self.service.delivery_sheet()), 500)
        order = self.service.place_order("cust-a", "12 High St", "Side gate")

        save_times, sheet_times = [], []
        for run in range(self.RUNS):
            started = time.perf_counter()
            self.service.update_note("cust-a", order.order_id, f"Side gate {run}")
            save_times.append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            result = call(self.app, "GET", "/delivery-sheet")
            sheet_times.append((time.perf_counter() - started) * 1000)
            self.assertEqual(result.status, 200)
            self.assertEqual(result.body.count("<tr><td>"), 500)
        detail = (f"note save ms={[round(t, 1) for t in save_times]}, "
                  f"sheet ms={[round(t, 1) for t in sheet_times]}")
        self.assertLess(min(save_times), 200, detail)
        self.assertLess(min(sheet_times), 1000, detail)


class Nfr5RoundTripTest(NfrTestCase):
    def test_nfr5_round_trip_identical_in_all_views(self):
        """NFR-5, BR-9, AC-12: stored identically, shown unchanged, served as UTF-8."""
        for value in NFR5_INPUTS:
            order_id = self.place_ok()
            self.assertEqual(self.save_note(order_id, value).status, 303)
            self.assertEqual(self.service.get_order(order_id).delivery_note, value)
            for name, result in self.three_views(order_id).items():
                with self.subTest(value=value, view=name):
                    self.assertIn(value, result.body)  # call() decodes the body as UTF-8
                    self.assertEqual(result.header("Content-Type"), "text/html; charset=utf-8")
                    self.assertIn('<meta charset="utf-8">', result.body)


if __name__ == "__main__":
    unittest.main()
