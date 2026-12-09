"""Typed errors raised by note validation (C-1) and the order service (C-4).

Each error carries the ``rule`` it enforces (for example ``"BR-3"``) and a
user-facing ``message``. Messages never contain note or address text, so they
are safe to log (NFR-3).
"""

from __future__ import annotations


class ShopError(Exception):
    """Base class. ``rule`` may be None when no business rule applies."""

    def __init__(self, rule: str | None, message: str) -> None:
        super().__init__(message)
        self.rule = rule
        self.message = message


class NoteValidationError(ShopError):
    """The note breaks BR-3 or BR-4 (HTTP 400)."""


class InvalidAddressError(ShopError):
    """The stand-in delivery address is missing or invalid (A-2, HTTP 400)."""

    def __init__(self, message: str) -> None:
        super().__init__("A-2", message)


class OrderNotFound(ShopError):
    """No order with that ID (HTTP 404)."""

    def __init__(self) -> None:
        super().__init__(None, "Order not found.")


class NotOrderOwner(ShopError):
    """The signed-in customer does not own the order (BR-7, HTTP 403)."""

    def __init__(self) -> None:
        super().__init__("BR-7", "You are not allowed to view or change this order.")


class NoteLocked(ShopError):
    """The order is no longer Placed, so its note is read-only (BR-6, HTTP 409)."""

    def __init__(self, status) -> None:
        super().__init__(
            "BR-6",
            "The delivery note can no longer be changed because the order is "
            f"{status.label}.",
        )
        self.status = status
