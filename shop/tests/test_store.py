"""IT-1: C-3 order store (FR-1, FR-5 store part, FR-7 columns, BR-3 DB backstop)."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from shop.models import OrderStatus
from shop.store import OrderStore
from shop.tests.helpers import START_TIME, temp_store


class StoreTest(unittest.TestCase):
    def test_fr1_create_and_get_round_trip(self):
        """FR-1, FR-7: every field round-trips, with and without a note."""
        with temp_store() as store:
            with_note = store.create("cust-a", "12 High St", "門の横 🚪 Côté jardin",
                                     START_TIME, START_TIME)
            without = store.create("cust-b", "1 Low Rd", None, None, START_TIME)
            got = store.get(with_note.order_id)
            self.assertEqual(got, with_note)
            self.assertEqual(got.customer_id, "cust-a")
            self.assertEqual(got.delivery_address, "12 High St")
            self.assertEqual(got.status, OrderStatus.PLACED)
            self.assertEqual(got.delivery_note, "門の横 🚪 Côté jardin")
            self.assertEqual(got.delivery_note_updated_at, START_TIME)
            self.assertEqual(got.created_at, START_TIME)
            self.assertIsNone(store.get(without.order_id).delivery_note)
            self.assertIsNone(store.get(without.order_id).delivery_note_updated_at)
            self.assertIsNone(store.get(999))

    def test_list_by_status_only_matching_in_id_order(self):
        with temp_store() as store:
            ids = [store.create("c", f"addr {i}", None, None, START_TIME).order_id
                   for i in range(4)]
            store.set_status(ids[2], OrderStatus.OUT_FOR_DELIVERY)
            store.set_status(ids[0], OrderStatus.OUT_FOR_DELIVERY)
            found = store.list_by_status(OrderStatus.OUT_FOR_DELIVERY)
            self.assertEqual([o.order_id for o in found], [ids[0], ids[2]])
            self.assertEqual([o.order_id for o in store.list_all()], ids)
            self.assertEqual(len(store.list_by_customer("c")), 4)
            self.assertEqual(store.list_by_customer("other"), [])

    def test_set_status_unknown_id_returns_false(self):
        with temp_store() as store:
            self.assertFalse(store.set_status(42, OrderStatus.DELIVERED))

    def test_br6_br7_update_note_if_placed_refuses(self):
        """BR-6, BR-7 (DD-5): wrong customer, non-Placed status or unknown ID change nothing."""
        with temp_store() as store:
            order = store.create("cust-a", "12 High St", "Side gate", START_TIME, START_TIME)
            later = START_TIME.replace(hour=10)
            self.assertFalse(store.update_note_if_placed(order.order_id, "cust-b", "x", later))
            self.assertFalse(store.update_note_if_placed(999, "cust-a", "x", later))
            store.set_status(order.order_id, OrderStatus.OUT_FOR_DELIVERY)
            self.assertFalse(store.update_note_if_placed(order.order_id, "cust-a", "x", later))
            stored = store.get(order.order_id)
            self.assertEqual(stored.delivery_note, "Side gate")
            self.assertEqual(stored.delivery_note_updated_at, START_TIME)

    def test_update_note_if_placed_saves(self):
        with temp_store() as store:
            order = store.create("cust-a", "12 High St", "Side gate", START_TIME, START_TIME)
            later = START_TIME.replace(hour=10)
            self.assertTrue(store.update_note_if_placed(order.order_id, "cust-a", None, later))
            stored = store.get(order.order_id)
            self.assertIsNone(stored.delivery_note)
            self.assertEqual(stored.delivery_note_updated_at, later)

    def test_br3_db_check_rejects_251_and_unknown_status(self):
        """BR-3 backstop: the CHECK constraints reject what C-1 and C-4 should never pass."""
        with temp_store() as store:
            with self.assertRaises(sqlite3.IntegrityError):
                store.create("c", "a", "x" * 251, START_TIME, START_TIME)
            store.create("c", "a", "x" * 250, START_TIME, START_TIME)
            with self.assertRaises(sqlite3.IntegrityError):
                with store._conn:
                    store._conn.execute(
                        "INSERT INTO orders (customer_id, delivery_address, status,"
                        " created_at) VALUES (?, ?, ?, ?)",
                        ("c", "a", "lost", "2026-12-01T09:00:00.000000Z"))
            with self.assertRaises(sqlite3.IntegrityError):
                store.create("c", "a", "", START_TIME, START_TIME)

    def test_user_version_and_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "shop.sqlite3"
            first = OrderStore(path)
            try:
                first.create("c", "a", None, None, START_TIME)
                self.assertEqual(first._conn.execute("PRAGMA user_version").fetchone()[0], 1)
            finally:
                first.close()
            second = OrderStore(path)
            try:
                self.assertEqual(len(second.list_all()), 1)
            finally:
                second.close()

    def test_missing_parent_folder_is_created(self):
        """DR-7: the store creates the database folder when it doesn't exist."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "var" / "nested" / "shop.sqlite3"
            store = OrderStore(path)
            store.close()
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
