"""C-7 HTML views (FR-8, FR-9, FR-10, NFR-1).

Every page is built from fixed templates. Every dynamic value goes through
``esc()`` and appears only in element text or in double-quoted attribute values,
never inside ``<script>``, ``style`` or a URL that is not built from an integer
order ID (DD-6). Notes are stored raw (DD-7) and escaped here, on output.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

from shop.models import Order, OrderStatus

NO_NOTE = "No note"
NO_TIME = "—"
EMPTY_SHEET = "No orders out for delivery."

_STYLE = (
    "body{font-family:sans-serif;margin:2em;max-width:60em}"
    "table{border-collapse:collapse}td,th{border:1px solid #999;padding:.3em .6em;text-align:left}"
    ".error{color:#a00;font-weight:bold}.info{color:#555}nav a{margin-right:1em}"
    "form.inline{display:inline}"
)


def esc(value) -> str:
    """The single escaping helper: text and double-quoted attribute contexts only."""
    return html.escape(str(value), quote=True)


def format_time(value: datetime | None) -> str:
    """Show a time as ``YYYY-MM-DD HH:MM:SS UTC``, or "—" when there is none (A-7)."""
    if value is None:
        return NO_TIME
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _note_text(order: Order) -> str:
    return NO_NOTE if order.delivery_note is None else order.delivery_note


def _page(title: str, body: str) -> str:
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{esc(title)} - Shop (stand-in)</title>\n<style>{_STYLE}</style>\n</head>\n<body>\n"
        "<nav><a href=\"/signin\">Sign in</a><a href=\"/orders\">My orders</a>"
        "<a href=\"/orders/new\">New order</a><a href=\"/delivery-sheet\">Delivery sheet</a>"
        "<a href=\"/support/orders\">Support</a><a href=\"/dispatch\">Dispatch</a></nav>\n"
        f"<h1>{esc(title)}</h1>\n{body}\n</body>\n</html>\n"
    )


def _message(message: str | None) -> str:
    return "" if not message else f"<p class=\"error\" role=\"alert\">{esc(message)}</p>\n"


def _post_form(action: str, inner: str, css_class: str = "") -> str:
    class_attr = f" class=\"{esc(css_class)}\"" if css_class else ""
    return (f"<form method=\"post\" action=\"{esc(action)}\" accept-charset=\"UTF-8\"{class_attr}>"
            f"{inner}</form>")


# Sign-in (IF-1) --------------------------------------------------------------

def render_signin(current_customer: str | None, entered: str = "",
                  message: str | None = None) -> str:
    if current_customer:
        status = (f"<p>Signed in as <strong>{esc(current_customer)}</strong>.</p>\n"
                  + _post_form("/signout", "<button type=\"submit\">Sign out</button>") + "\n")
    else:
        status = "<p>Not signed in.</p>\n"
    form = _post_form(
        "/signin",
        "<label for=\"customer_id\">Customer ID</label> "
        f"<input type=\"text\" id=\"customer_id\" name=\"customer_id\" value=\"{esc(entered)}\"> "
        "<button type=\"submit\">Sign in</button>",
    )
    body = (
        "<p class=\"info\">Stand-in sign-in for local testing: no password, not for "
        "deployment.</p>\n" + status + _message(message) + form
    )
    return _page("Sign in", body)


# Customer pages (IF-2, IF-3) -------------------------------------------------

def render_new_order(address: str = "", note: str = "", message: str | None = None) -> str:
    form = _post_form(
        "/orders",
        "<p><label for=\"delivery_address\">Delivery address</label><br>"
        "<input type=\"text\" id=\"delivery_address\" name=\"delivery_address\" size=\"60\" "
        f"value=\"{esc(address)}\"></p>"
        "<p><label for=\"note\">Delivery note (optional)</label><br>"
        f"<input type=\"text\" id=\"note\" name=\"note\" size=\"60\" value=\"{esc(note)}\"></p>"
        "<p><button type=\"submit\">Place order</button></p>",
    )
    return _page("New order", _message(message) + form)


def render_order_list(customer_id: str, orders: list[Order]) -> str:
    if not orders:
        rows = "<p>You have no orders yet.</p>"
    else:
        rows = "<table>\n<tr><th>Order</th><th>Status</th><th>Delivery note</th></tr>\n" + "".join(
            f"<tr><td><a href=\"/orders/{esc(o.order_id)}\">{esc(o.order_id)}</a></td>"
            f"<td>{esc(o.status.label)}</td><td>{esc(_note_text(o))}</td></tr>\n"
            for o in orders
        ) + "</table>"
    body = f"<p>Orders for <strong>{esc(customer_id)}</strong>.</p>\n{rows}"
    return _page("My orders", body)


def _order_details(order: Order) -> str:
    return (
        "<dl>\n"
        f"<dt>Order</dt><dd>{esc(order.order_id)}</dd>\n"
        f"<dt>Status</dt><dd>{esc(order.status.label)}</dd>\n"
        f"<dt>Delivery address</dt><dd>{esc(order.delivery_address)}</dd>\n"
        f"<dt>Delivery note</dt><dd>{esc(_note_text(order))}</dd>\n"
        f"<dt>Note last changed</dt><dd>{esc(format_time(order.delivery_note_updated_at))}</dd>\n"
        "</dl>\n"
    )


def locked_message(order: Order) -> str:
    return ("The delivery note can no longer be changed because the order is "
            f"{order.status.label}.")


def render_order_page(order: Order, entered_note: str | None = None,
                      message: str | None = None) -> str:
    """The customer's order page (IF-3). Note forms only while Placed (BR-6).

    Save and Clear are two separate forms, each sending exactly one ``note``
    field, so the duplicate-field rule never rejects a Clear (DR-2).
    """
    if order.status is OrderStatus.PLACED:
        value = entered_note if entered_note is not None else (order.delivery_note or "")
        action = f"/orders/{order.order_id:d}/note"
        save = _post_form(
            action,
            "<label for=\"note\">Delivery note</label> "
            f"<input type=\"text\" id=\"note\" name=\"note\" size=\"60\" value=\"{esc(value)}\"> "
            "<button type=\"submit\">Save note</button>",
        )
        clear = _post_form(
            action,
            "<input type=\"hidden\" name=\"note\" value=\"\">"
            "<button type=\"submit\">Clear note</button>",
        )
        editing = f"{_message(message)}{save}\n{clear}\n"
    else:
        editing = f"<p class=\"error\">{esc(locked_message(order))}</p>\n"
    return _page(f"Order {order.order_id:d}", _order_details(order) + editing)


# Delivery sheet (IF-5) and support view (IF-6): read-only, no POST forms ------

def render_delivery_sheet(orders: list[Order]) -> str:
    if not orders:
        return _page("Delivery sheet", f"<p>{esc(EMPTY_SHEET)}</p>")
    rows = "".join(
        f"<tr><td>{esc(o.order_id)}</td><td>{esc(o.delivery_address)}</td>"
        f"<td>{esc(_note_text(o))}</td></tr>\n"
        for o in orders
    )
    table = ("<table>\n<tr><th>Order</th><th>Delivery address</th><th>Delivery note</th></tr>\n"
             f"{rows}</table>")
    return _page("Delivery sheet", table)


def render_support_list(orders: list[Order], message: str | None = None,
                        entered: str = "") -> str:
    lookup = (
        "<form method=\"get\" action=\"/support/orders\">"
        "<label for=\"order_id\">Find order</label> "
        f"<input type=\"text\" id=\"order_id\" name=\"order_id\" value=\"{esc(entered)}\"> "
        "<button type=\"submit\">Show</button></form>\n"
    )
    if not orders:
        rows = "<p>No orders.</p>"
    else:
        rows = "<table>\n<tr><th>Order</th><th>Status</th></tr>\n" + "".join(
            f"<tr><td><a href=\"/support/orders/{esc(o.order_id)}\">{esc(o.order_id)}</a></td>"
            f"<td>{esc(o.status.label)}</td></tr>\n"
            for o in orders
        ) + "</table>"
    return _page("Support: orders", _message(message) + lookup + rows)


def render_support_order(order: Order) -> str:
    body = ("<p class=\"info\">Read-only view.</p>\n" + _order_details(order)
            + "<p><a href=\"/support/orders\">All orders</a></p>")
    return _page(f"Support: order {order.order_id:d}", body)


# Dispatch (IF-7), a stand-in for fulfilment ------------------------------------

def render_dispatch(orders: list[Order]) -> str:
    if not orders:
        return _page("Dispatch (stand-in)", "<p>No orders.</p>")
    rows = []
    for o in orders:
        options = "".join(
            f"<option value=\"{esc(s.value)}\"{' selected' if s is o.status else ''}>"
            f"{esc(s.label)}</option>"
            for s in OrderStatus
        )
        form = _post_form(
            f"/dispatch/orders/{o.order_id:d}/status",
            f"<select name=\"status\" aria-label=\"Status of order {esc(o.order_id)}\">{options}"
            "</select> <button type=\"submit\">Set status</button>",
            css_class="inline",
        )
        rows.append(f"<tr><td>{esc(o.order_id)}</td><td>{esc(o.status.label)}</td>"
                    f"<td>{form}</td></tr>\n")
    table = ("<p class=\"info\">Stand-in for fulfilment: any status change is allowed.</p>\n"
             "<table>\n<tr><th>Order</th><th>Status</th><th>Change</th></tr>\n"
             + "".join(rows) + "</table>")
    return _page("Dispatch (stand-in)", table)


# Errors ------------------------------------------------------------------------

def render_error(title: str, message: str) -> str:
    """An error page with the message only, never order details."""
    return _page(title, _message(message))
