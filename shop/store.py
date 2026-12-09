"""C-3 Order store: the SQLite schema and parameterised reads and writes.

Every statement uses ``?`` placeholders; no SQL is built from strings. Each
write runs in its own transaction (``with self._conn:``). The CHECK constraints
are a backstop: the rules themselves are enforced in C-1 and C-4.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from shop.models import Order, OrderStatus

SCHEMA_VERSION = 1
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    delivery_address TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('placed', 'out_for_delivery', 'delivered', 'cancelled')),
    delivery_note TEXT
        CHECK (delivery_note IS NULL OR length(delivery_note) BETWEEN 1 AND 250),
    delivery_note_updated_at TEXT,
    created_at TEXT NOT NULL
)
"""
_CREATE_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status)",
    "CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders (customer_id)",
)
_COLUMNS = (
    "order_id, customer_id, delivery_address, status, delivery_note, "
    "delivery_note_updated_at, created_at"
)
_SELECT = "SELECT " + _COLUMNS + " FROM orders"


def format_time(value: datetime) -> str:
    """Write a datetime as UTC ISO 8601 with microseconds and ``Z`` (A8, DD-9)."""
    return value.astimezone(timezone.utc).strftime(TIME_FORMAT)


def parse_time(text: str) -> datetime:
    """Read a stored time. ``fromisoformat`` is not used: 3.10 rejects ``Z``."""
    return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)


def _optional_time(value: datetime | None) -> str | None:
    return None if value is None else format_time(value)


def _row_to_order(row: tuple) -> Order:
    order_id, customer_id, address, status, note, note_time, created = row
    return Order(
        order_id=order_id,
        customer_id=customer_id,
        delivery_address=address,
        status=OrderStatus(status),
        delivery_note=note,
        delivery_note_updated_at=None if note_time is None else parse_time(note_time),
        created_at=parse_time(created),
    )


class OrderStore:
    """Orders in one SQLite file. Call ``close()`` when done (Windows locks open files)."""

    def __init__(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path))
        with self._conn:
            self._conn.execute(_CREATE_TABLE)
            for statement in _CREATE_INDEXES:
                self._conn.execute(statement)
        # PRAGMA takes no parameters; the value is a fixed literal (SCHEMA_VERSION).
        self._conn.execute("PRAGMA user_version = 1")

    def close(self) -> None:
        self._conn.close()

    def create(
        self,
        customer_id: str,
        delivery_address: str,
        note: str | None,
        note_updated_at: datetime | None,
        created_at: datetime,
    ) -> Order:
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO orders (customer_id, delivery_address, status, delivery_note,"
                " delivery_note_updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    customer_id,
                    delivery_address,
                    OrderStatus.PLACED.value,
                    note,
                    _optional_time(note_updated_at),
                    format_time(created_at),
                ),
            )
        return self.get(cursor.lastrowid)

    def get(self, order_id: int) -> Order | None:
        row = self._conn.execute(_SELECT + " WHERE order_id = ?", (order_id,)).fetchone()
        return None if row is None else _row_to_order(row)

    def list_by_customer(self, customer_id: str) -> list[Order]:
        return self._query(" WHERE customer_id = ? ORDER BY order_id", (customer_id,))

    def list_all(self) -> list[Order]:
        return self._query(" ORDER BY order_id", ())

    def list_by_status(self, status: OrderStatus) -> list[Order]:
        return self._query(" WHERE status = ? ORDER BY order_id", (OrderStatus(status).value,))

    def set_status(self, order_id: int, status: OrderStatus) -> bool:
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE orders SET status = ? WHERE order_id = ?",
                (OrderStatus(status).value, order_id),
            )
        return cursor.rowcount == 1

    def update_note_if_placed(
        self, order_id: int, customer_id: str, note: str | None, updated_at: datetime
    ) -> bool:
        """The single conditional UPDATE of DD-5: owner and Placed are checked atomically."""
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE orders SET delivery_note = ?, delivery_note_updated_at = ?"
                " WHERE order_id = ? AND customer_id = ? AND status = ?",
                (note, format_time(updated_at), order_id, customer_id,
                 OrderStatus.PLACED.value),
            )
        return cursor.rowcount == 1

    def _query(self, where: str, params: tuple) -> list[Order]:
        rows = self._conn.execute(_SELECT + where, params).fetchall()
        return [_row_to_order(row) for row in rows]
