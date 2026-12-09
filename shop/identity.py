"""C-5 Stand-in identity (A1, DD-3). NOT authentication.

The customer ID lives in the ``shop_customer`` cookie, set by the stand-in
sign-in page without any password. This module is the single place that a later
sign-in story replaces (R-2). An invalid or missing cookie means signed out.
"""

from __future__ import annotations

import re

COOKIE_NAME = "shop_customer"
_CUSTOMER_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
MSG_BAD_CUSTOMER_ID = "Customer ID must be 1–64 letters, digits, '-' or '_'."


def valid_customer_id(value: str | None) -> bool:
    """A-1: 1 to 64 ASCII letters, digits, '-' or '_'."""
    return value is not None and _CUSTOMER_ID.fullmatch(value) is not None


def current_customer(environ: dict) -> str | None:
    """The customer ID from the first ``shop_customer`` cookie, or None if absent or invalid.

    The header is split by hand: ``http.cookies.SimpleCookie`` silently stops
    at the first malformed pair (DR-3).
    """
    header = environ.get("HTTP_COOKIE") or ""
    for pair in header.split(";"):
        name, separator, value = pair.partition("=")
        if separator and name.strip() == COOKIE_NAME:
            value = value.strip()
            return value if valid_customer_id(value) else None
    return None


def signin_cookie(customer_id: str) -> str:
    """The Set-Cookie value for a validated customer ID."""
    if not valid_customer_id(customer_id):
        raise ValueError("invalid customer ID")
    return f"{COOKIE_NAME}={customer_id}; Path=/; HttpOnly; SameSite=Lax"


def signout_cookie() -> str:
    return f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
