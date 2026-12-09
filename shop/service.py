"""C-4 Order service (IF-8): the use cases and the rules BR-6, BR-7 and BR-8.

The service takes an injected clock (DD-9) and raises the typed errors in
``shop.errors``. It knows nothing about HTTP or HTML (DD-4).
"""

from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from typing import Callable

from shop.errors import (
    InvalidAddressError,
    NoteLocked,
    NotOrderOwner,
    OrderNotFound,
)
from shop.models import Order, OrderStatus
from shop.notes import normalise_note
from shop.store import OrderStore

MAX_ADDRESS_LENGTH = 200
MSG_ADDRESS_REQUIRED = "Please enter a delivery address."
MSG_ADDRESS_TOO_LONG = (
    "The delivery address can be at most 200 characters (you entered {length})."
)
MSG_ADDRESS_CONTROL = (
    "The delivery address must be a single line of text without line breaks, tabs "
    "or other control characters."
)


def default_utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalise_address(raw: str | None) -> str:
    """Stand-in address check (A-2): trimmed, required, at most 200 characters, no Cc."""
    trimmed = (raw or "").strip()
    if not trimmed:
        raise InvalidAddressError(MSG_ADDRESS_REQUIRED)
    if len(trimmed) > MAX_ADDRESS_LENGTH:
        raise InvalidAddressError(MSG_ADDRESS_TOO_LONG.format(length=len(trimmed)))
    if any(unicodedata.category(ch) == "Cc" for ch in trimmed):
        raise InvalidAddressError(MSG_ADDRESS_CONTROL)
    return trimmed


class OrderService:
    def __init__(self, store: OrderStore,
                 clock: Callable[[], datetime] = default_utc_now) -> None:
        self._store = store
        self._clock = clock

    # Placement and queries -------------------------------------------------

    def place_order(self, customer_id: str, delivery_address: str | None,
                    note: str | None) -> Order:
        """FR-2, FR-3, FR-7. Nothing is written if the address or the note is invalid."""
        address = normalise_address(delivery_address)
        value = normalise_note(note)
        now = self._clock()  # one time for the whole operation (DD-9)
        note_time = now if value is not None else None  # BR-8
        return self._store.create(customer_id, address, value, note_time, now)

    def list_customer_orders(self, customer_id: str) -> list[Order]:
        return self._store.list_by_customer(customer_id)

    def get_customer_order(self, customer_id: str, order_id: int) -> Order:
        """The order, if it exists and the customer owns it (BR-7)."""
        order = self.get_order(order_id)
        if order.customer_id != customer_id:
            raise NotOrderOwner()
        return order

    def get_order(self, order_id: int) -> Order:
        order = self._store.get(order_id)
        if order is None:
            raise OrderNotFound()
        return order

    def list_orders(self) -> list[Order]:
        return self._store.list_all()

    def delivery_sheet(self) -> list[Order]:
        """FR-8: orders Out for delivery, by order ID."""
        return self._store.list_by_status(OrderStatus.OUT_FOR_DELIVERY)

    def set_status(self, order_id: int, status: OrderStatus) -> Order:
        """FR-11 stand-in: any transition is allowed (A-3)."""
        if not self._store.set_status(order_id, OrderStatus(status)):
            raise OrderNotFound()
        return self.get_order(order_id)

    # Note update -------------------------------------------------------------

    def update_note(self, customer_id: str, order_id: int, note: str | None) -> Order:
        """FR-4 to FR-7. Errors in fixed precedence (DR-1): 404, 403, 409, then 400.

        The order is read first only to pick the error; the conditional UPDATE
        (DD-5) is what decides whether the save happens.
        """
        self._check_note_editable(customer_id, self._store.get(order_id))
        value = normalise_note(note)
        saved = self._store.update_note_if_placed(order_id, customer_id, value, self._clock())
        if not saved:
            # The status or owner changed after the first read: report the current reason.
            current = self._store.get(order_id)
            self._check_note_editable(customer_id, current)
            # Unreachable unless the row changed and changed back; never save silently.
            raise RuntimeError("conditional note update matched no row")
        return self.get_order(order_id)

    @staticmethod
    def _check_note_editable(customer_id: str, order: Order | None) -> None:
        if order is None:
            raise OrderNotFound()
        if order.customer_id != customer_id:
            raise NotOrderOwner()
        if order.status is not OrderStatus.PLACED:
            raise NoteLocked(order.status)  # BR-6
