"""IT-3 and IT-4: C-4 order service (FR-2, FR-4 to FR-9, FR-11; BR-1, BR-6, BR-7, BR-8)."""

import unittest
from unittest import mock

from shop.errors import (
    InvalidAddressError,
    NoteLocked,
    NoteValidationError,
    NotOrderOwner,
    OrderNotFound,
)
from shop.models import OrderStatus
from shop.service import OrderService
from shop.tests.helpers import START_TIME, FakeClock, temp_store

LOCKED_STATUSES = (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED, OrderStatus.CANCELLED)


class ServiceTestCase(unittest.TestCase):
    def setUp(self):
        context = temp_store()
        self.store = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.clock = FakeClock()
        self.service = OrderService(self.store, self.clock)

    def place(self, note="Side gate is open", customer="cust-a"):
        return self.service.place_order(customer, "12 High St", note)


class PlacementTest(ServiceTestCase):
    def test_br8_placement_with_note_sets_time_equal_created_at(self):
        """AC-1, BR-8, FR-2, FR-7: the note time equals the placement time."""
        order = self.place()
        self.assertEqual(order.status, OrderStatus.PLACED)
        self.assertEqual(order.customer_id, "cust-a")
        self.assertEqual(order.delivery_address, "12 High St")
        self.assertEqual(order.delivery_note, "Side gate is open")
        self.assertEqual(order.created_at, START_TIME)
        self.assertEqual(order.delivery_note_updated_at, order.created_at)

    def test_br1_br8_placement_without_note_has_no_time(self):
        """AC-2, BR-1, BR-8: no note, empty or spaces → no note and no time."""
        for note in (None, "", "   "):
            with self.subTest(note=note):
                order = self.place(note)
                self.assertIsNone(order.delivery_note)
                self.assertIsNone(order.delivery_note_updated_at)

    def test_placement_invalid_note_creates_no_order(self):
        """AC-3, FR-3: an invalid note at placement creates no order."""
        for note, rule in (("x" * 251, "BR-3"), ("Side\ngate", "BR-4")):
            with self.subTest(rule=rule):
                with self.assertRaises(NoteValidationError) as caught:
                    self.place(note)
                self.assertEqual(caught.exception.rule, rule)
        self.assertEqual(self.service.list_orders(), [])

    def test_invalid_address_creates_no_order(self):
        """A-2: the stand-in address is required, at most 200 characters, single line."""
        for address in (None, "", "   ", "a" * 201, "12\nHigh St"):
            with self.subTest(address=address):
                with self.assertRaises(InvalidAddressError):
                    self.service.place_order("cust-a", address, "fine")
        self.assertEqual(self.service.list_orders(), [])
        self.assertEqual(self.service.place_order("c", "  1 Road  ", None).delivery_address,
                         "1 Road")

    def test_get_customer_order_not_found_and_not_owner(self):
        """BR-7, FR-6."""
        order = self.place()
        self.assertEqual(self.service.get_customer_order("cust-a", order.order_id), order)
        with self.assertRaises(OrderNotFound):
            self.service.get_customer_order("cust-a", 999)
        with self.assertRaises(NotOrderOwner):
            self.service.get_customer_order("cust-b", order.order_id)

    def test_list_customer_orders_only_own(self):
        mine = self.place()
        self.place(customer="cust-b")
        self.assertEqual(self.service.list_customer_orders("cust-a"), [mine])

    def test_fr11_set_status_any_transition(self):
        """FR-11, A-3: any status change is allowed; unknown ID → OrderNotFound."""
        order = self.place()
        for status in (OrderStatus.CANCELLED, OrderStatus.PLACED, OrderStatus.DELIVERED,
                       OrderStatus.OUT_FOR_DELIVERY, OrderStatus.PLACED):
            self.assertEqual(self.service.set_status(order.order_id, status).status, status)
        with self.assertRaises(OrderNotFound):
            self.service.set_status(999, OrderStatus.DELIVERED)

    def test_fr8_delivery_sheet_only_out_for_delivery(self):
        """FR-8: only Out for delivery orders, in ID order."""
        orders = [self.place() for _ in range(4)]
        self.service.set_status(orders[3].order_id, OrderStatus.OUT_FOR_DELIVERY)
        self.service.set_status(orders[1].order_id, OrderStatus.OUT_FOR_DELIVERY)
        self.service.set_status(orders[2].order_id, OrderStatus.DELIVERED)
        sheet = self.service.delivery_sheet()
        self.assertEqual([o.order_id for o in sheet], [orders[1].order_id, orders[3].order_id])

    def test_fr9_get_order_for_support(self):
        order = self.place()
        self.assertEqual(self.service.get_order(order.order_id), order)
        with self.assertRaises(OrderNotFound):
            self.service.get_order(999)


class UpdateNoteTest(ServiceTestCase):
    def test_br6_locked_for_each_non_placed_status(self):
        """AC-7, BR-6, FR-5: change and clear are refused; note and time unchanged."""
        for status in LOCKED_STATUSES:
            with self.subTest(status=status):
                order = self.place()
                self.service.set_status(order.order_id, status)
                self.clock.advance(60)
                for note in ("Leave with number 12", "", None):
                    with self.assertRaises(NoteLocked) as caught:
                        self.service.update_note("cust-a", order.order_id, note)
                    self.assertEqual(caught.exception.rule, "BR-6")
                    self.assertEqual(
                        caught.exception.message,
                        "The delivery note can no longer be changed because the order is "
                        f"{status.label}.")
                stored = self.service.get_order(order.order_id)
                self.assertEqual(stored.delivery_note, "Side gate is open")
                self.assertEqual(stored.delivery_note_updated_at, order.delivery_note_updated_at)

    def test_br7_non_owner_rejected(self):
        """AC-8, BR-7, FR-6: another customer cannot change or clear the note."""
        order = self.place()
        self.clock.advance(60)
        for note in ("Leave with number 12", ""):
            with self.assertRaises(NotOrderOwner):
                self.service.update_note("cust-b", order.order_id, note)
        stored = self.service.get_order(order.order_id)
        self.assertEqual(stored.delivery_note, "Side gate is open")
        self.assertEqual(stored.delivery_note_updated_at, START_TIME)

    def test_br8_change_and_clear_update_time(self):
        """AC-6, BR-8, FR-4, FR-7: each successful save, including clearing, moves the time."""
        order = self.place()
        self.clock.advance(60)
        changed = self.service.update_note("cust-a", order.order_id, "Leave with number 12")
        self.assertEqual(changed.delivery_note, "Leave with number 12")
        self.assertEqual(changed.delivery_note_updated_at, self.clock.now)
        self.assertGreater(changed.delivery_note_updated_at, order.delivery_note_updated_at)
        self.clock.advance(60)
        cleared = self.service.update_note("cust-a", order.order_id, "   ")
        self.assertIsNone(cleared.delivery_note)
        self.assertEqual(cleared.delivery_note_updated_at, self.clock.now)
        self.assertGreater(cleared.delivery_note_updated_at, changed.delivery_note_updated_at)

    def test_br8_add_note_to_order_placed_without_one(self):
        """BR-8, FR-4: adding a note later sets the time."""
        order = self.place(None)
        self.clock.advance(5)
        added = self.service.update_note("cust-a", order.order_id, "Ring twice")
        self.assertEqual(added.delivery_note, "Ring twice")
        self.assertEqual(added.delivery_note_updated_at, self.clock.now)

    def test_br8_rejected_save_keeps_time(self):
        """BR-8, FR-3: an invalid note changes neither the note nor its time."""
        order = self.place()
        self.clock.advance(60)
        for note in ("x" * 251, "Side\tgate"):
            with self.assertRaises(NoteValidationError):
                self.service.update_note("cust-a", order.order_id, note)
        stored = self.service.get_order(order.order_id)
        self.assertEqual(stored.delivery_note, "Side gate is open")
        self.assertEqual(stored.delivery_note_updated_at, START_TIME)

    def test_br8_resave_same_text_updates_time(self):
        """BR-8, A-4: saving the same text again is a successful save."""
        order = self.place()
        self.clock.advance(1)
        again = self.service.update_note("cust-a", order.order_id, "Side gate is open")
        self.assertEqual(again.delivery_note, "Side gate is open")
        self.assertEqual(again.delivery_note_updated_at, self.clock.now)

    def test_br2_br4_update_trims_then_validates(self):
        """AC-4, AC-5, BR-2, BR-4 through the service."""
        order = self.place("Side gate")
        trimmed = self.service.update_note("cust-a", order.order_id, "  Leave with number 12  ")
        self.assertEqual(trimmed.delivery_note, "Leave with number 12")

    def test_dr1_precedence(self):
        """DR-1: 404, then 403, then 409, then 400, even when the note is also invalid."""
        too_long = "x" * 251
        order = self.place()
        with self.assertRaises(OrderNotFound):
            self.service.update_note("cust-a", 999, too_long)
        with self.assertRaises(NotOrderOwner):
            self.service.update_note("cust-b", order.order_id, too_long)
        with self.assertRaises(NoteValidationError):
            self.service.update_note("cust-a", order.order_id, too_long)
        self.service.set_status(order.order_id, OrderStatus.OUT_FOR_DELIVERY)
        with self.assertRaises(NoteLocked):
            self.service.update_note("cust-a", order.order_id, too_long)

    def test_conditional_update_race(self):
        """BR-6, DD-5: if the status changes after the first read, the UPDATE refuses the save."""
        order = self.place()
        stale = self.service.get_order(order.order_id)  # still Placed
        self.service.set_status(order.order_id, OrderStatus.OUT_FOR_DELIVERY)
        real_get = self.store.get
        reads = []

        def first_read_is_stale(order_id):
            reads.append(order_id)
            return stale if len(reads) == 1 else real_get(order_id)

        with mock.patch.object(self.store, "get", side_effect=first_read_is_stale):
            with self.assertRaises(NoteLocked) as caught:
                self.service.update_note("cust-a", order.order_id, "Leave with number 12")
        self.assertEqual(caught.exception.status, OrderStatus.OUT_FOR_DELIVERY)
        self.assertEqual(self.service.get_order(order.order_id).delivery_note,
                         "Side gate is open")


if __name__ == "__main__":
    unittest.main()
