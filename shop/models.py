"""C-2 Order model: the order record and its statuses (FR-1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class OrderStatus(str, Enum):
    """Order statuses (A2). A ``str`` mixin, because ``StrEnum`` needs 3.11."""

    PLACED = "placed"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    OrderStatus.PLACED: "Placed",
    OrderStatus.OUT_FOR_DELIVERY: "Out for delivery",
    OrderStatus.DELIVERED: "Delivered",
    OrderStatus.CANCELLED: "Cancelled",
}


@dataclass(frozen=True)
class Order:
    """One order. Times are timezone-aware UTC datetimes."""

    order_id: int
    customer_id: str
    delivery_address: str
    status: OrderStatus
    delivery_note: str | None
    delivery_note_updated_at: datetime | None
    created_at: datetime
