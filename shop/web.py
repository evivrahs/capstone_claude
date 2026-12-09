"""C-6 Web app: WSGI routing, form parsing, error mapping, security headers, logging.

The web layer holds no business rules (DD-4): it parses the request, asks C-5
who the customer is, calls the order service (C-4) and renders C-7 views.
Logs carry request metadata and rule IDs only, never bodies, notes, addresses
or cookie values (DD-11, NFR-3).
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Callable
from urllib.parse import parse_qsl, urlsplit
from wsgiref.simple_server import WSGIRequestHandler, make_server

from shop import identity, views
from shop.errors import (
    InvalidAddressError,
    NoteLocked,
    NoteValidationError,
    NotOrderOwner,
    OrderNotFound,
    ShopError,
)
from shop.models import OrderStatus
from shop.service import OrderService

logger = logging.getLogger("shop")

MAX_BODY_BYTES = 16 * 1024
SECURITY_HEADERS = [
    ("Content-Security-Policy",
     "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
     "base-uri 'none'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    # Must not be "no-referrer" while check_same_origin exists: under that policy
    # browsers send "Origin: null" on same-origin form posts, which the check
    # rejects (CR-1). "same-origin" keeps the real Origin on our own posts and sends
    # no Referer to other sites. No note or address is ever in a URL (NFR-3).
    ("Referrer-Policy", "same-origin"),
]
MSG_SERVER_ERROR = "Something went wrong. Please try again."
MSG_PAGE_NOT_FOUND = "Page not found."
MSG_CROSS_SITE = "Cross-site request rejected."
MSG_TOO_LARGE = "The form is too large."
MSG_BAD_ENCODING = "The form must be sent as UTF-8."
MSG_DUPLICATE_FIELD = "Each form field may be sent only once."
MSG_UNKNOWN_STATUS = "Unknown status."
MSG_ORDER_ID = "Enter an order number."

_ORDER_ID = r"(?P<order_id>\d{1,18})"  # 18 digits always fit SQLite's 64-bit integer
_ERROR_STATUS = {  # DD-13
    NoteValidationError: 400,
    InvalidAddressError: 400,
    NotOrderOwner: 403,
    OrderNotFound: 404,
    NoteLocked: 409,
}


class RequestRejected(Exception):
    """A request refused by the web layer before it reaches a handler."""

    def __init__(self, status: int, message: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.message = message
        self.reason = reason


@dataclass
class Request:
    environ: dict
    method: str
    template: str
    params: dict
    form: dict = field(default_factory=dict)
    customer: str | None = None

    @property
    def order_id(self) -> int:
        return int(self.params["order_id"])


@dataclass
class Response:
    status: int
    body: str = ""
    headers: list = field(default_factory=list)


def redirect(location: str, headers: list | None = None) -> Response:
    """303 See Other: Post/Redirect/Get after every successful POST."""
    return Response(303, "", [("Location", location)] + (headers or []))


def html_page(status: int, body: str) -> Response:
    return Response(status, body)


@dataclass
class Route:
    method: str
    template: str  # logged instead of the real path, e.g. "POST /orders/{id}/note"
    pattern: re.Pattern
    handler: Callable[[Request], Response]
    customer_only: bool = False


class ShopApp:
    """The WSGI callable. Build it with ``create_app(service)``."""

    def __init__(self, service: OrderService) -> None:
        self.service = service
        self.routes = [
            # IF-1: stand-in sign-in
            self._route("GET", "/signin", self.signin_form),
            self._route("POST", "/signin", self.signin),
            self._route("POST", "/signout", self.signout),
            # IF-2 to IF-4: customer routes, signed-in customer only
            self._route("GET", "/orders/new", self.new_order_form, customer_only=True),
            self._route("POST", "/orders", self.place_order, customer_only=True),
            self._route("GET", "/orders", self.list_orders, customer_only=True),
            self._route("GET", "/orders/{id}", self.show_order, customer_only=True),
            self._route("POST", "/orders/{id}/note", self.update_note, customer_only=True),
            # IF-5, IF-6: read-only, no login in this story (A1)
            self._route("GET", "/delivery-sheet", self.delivery_sheet),
            self._route("GET", "/support/orders", self.support_list),
            self._route("GET", "/support/orders/{id}", self.support_order),
            # IF-7: stand-in for fulfilment (DD-12); not for deployment (R-2)
            self._route("GET", "/dispatch", self.dispatch_list),
            self._route("POST", "/dispatch/orders/{id}/status", self.dispatch_status),
        ]

    @staticmethod
    def _route(method, template, handler, customer_only=False) -> Route:
        regex = "^" + re.escape(template).replace(re.escape("{id}"), _ORDER_ID) + "$"
        return Route(method, f"{method} {template}", re.compile(regex), handler, customer_only)

    # WSGI entry point ---------------------------------------------------------

    def __call__(self, environ, start_response):
        started = time.perf_counter()
        method = environ.get("REQUEST_METHOD", "GET").upper()
        template = f"{method} (unmatched)"
        try:
            route, params, allowed = self._match(method, environ.get("PATH_INFO") or "/")
            if route is None:
                response = self._unmatched(allowed)
            else:
                template = route.template
                response = self._handle(route, environ, method, params)
        except Exception as exc:  # top-level handler: never leak details to the client
            logger.error("unhandled error type=%s route=%s", type(exc).__name__, template,
                         exc_info=True)
            response = html_page(500, views.render_error("Error", MSG_SERVER_ERROR))
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info("request method=%s route=%s status=%d duration_ms=%.1f",
                    method, template, response.status, elapsed_ms)
        return self._send(response, start_response)

    def _match(self, method: str, path: str):
        allowed = []
        for route in self.routes:
            found = route.pattern.match(path)
            if found:
                if route.method == method:
                    return route, found.groupdict(), allowed
                allowed.append(route.method)
        return None, {}, allowed

    @staticmethod
    def _unmatched(allowed: list) -> Response:
        if allowed:
            response = html_page(405, views.render_error("Not allowed",
                                                         "This page can't be changed."))
            response.headers.append(("Allow", ", ".join(sorted(set(allowed)))))
            return response
        return html_page(404, views.render_error("Not found", MSG_PAGE_NOT_FOUND))

    def _handle(self, route: Route, environ: dict, method: str, params: dict) -> Response:
        request = Request(environ, method, route.template, params)
        try:
            if method == "POST":
                check_same_origin(environ)
                request.form = read_form(environ)
            request.customer = identity.current_customer(environ)
            if route.customer_only and request.customer is None:
                return redirect("/signin")
            return route.handler(request)
        except RequestRejected as rejected:
            logger.info("request rejected reason=%s route=%s", rejected.reason, route.template)
            return html_page(rejected.status, views.render_error("Error", rejected.message))
        except ShopError as error:
            return self._shop_error(error, route.template)

    @staticmethod
    def _shop_error(error: ShopError, template: str) -> Response:
        """Generic mapping (DD-13). The page shows the message only, no order details."""
        status = _ERROR_STATUS.get(type(error), 400)
        log_rejection(error, template)
        return html_page(status, views.render_error(HTTPStatus(status).phrase, error.message))

    @staticmethod
    def _send(response: Response, start_response):
        body = response.body.encode("utf-8")
        headers = [("Content-Type", "text/html; charset=utf-8"),
                   ("Content-Length", str(len(body)))]
        headers += SECURITY_HEADERS + response.headers
        start_response(f"{response.status} {HTTPStatus(response.status).phrase}", headers)
        return [body]

    # IF-1: stand-in sign-in ---------------------------------------------------

    def signin_form(self, request: Request) -> Response:
        return html_page(200, views.render_signin(request.customer))

    def signin(self, request: Request) -> Response:
        customer_id = (request.form.get("customer_id") or "").strip()
        if not identity.valid_customer_id(customer_id):
            logger.info("request rejected rule=A-1 route=%s", request.template)
            page = views.render_signin(request.customer, customer_id,
                                       identity.MSG_BAD_CUSTOMER_ID)
            return html_page(400, page)
        return redirect("/orders", [("Set-Cookie", identity.signin_cookie(customer_id))])

    def signout(self, request: Request) -> Response:
        return redirect("/signin", [("Set-Cookie", identity.signout_cookie())])

    # IF-2: place an order -----------------------------------------------------

    def new_order_form(self, request: Request) -> Response:
        return html_page(200, views.render_new_order())

    def place_order(self, request: Request) -> Response:
        address = request.form.get("delivery_address")
        note = request.form.get("note")
        try:
            order = self.service.place_order(request.customer, address, note)
        except (NoteValidationError, InvalidAddressError) as error:
            log_rejection(error, request.template)
            page = views.render_new_order(address or "", note or "", error.message)
            return html_page(400, page)
        return redirect(f"/orders/{order.order_id:d}")

    # IF-3: customer view ------------------------------------------------------

    def list_orders(self, request: Request) -> Response:
        orders = self.service.list_customer_orders(request.customer)
        return html_page(200, views.render_order_list(request.customer, orders))

    def show_order(self, request: Request) -> Response:
        order = self.service.get_customer_order(request.customer, request.order_id)
        return html_page(200, views.render_order_page(order))

    # IF-4: add, change or clear the note --------------------------------------

    def update_note(self, request: Request) -> Response:
        """Errors in the service's fixed precedence (DR-1): 404, 403, 409, then 400.

        Clear needs no special code: the Clear form posts ``note=""`` (DR-2).
        """
        note = request.form.get("note")
        try:
            self.service.update_note(request.customer, request.order_id, note)
        except NoteLocked as error:
            log_rejection(error, request.template)
            order = self.service.get_customer_order(request.customer, request.order_id)
            return html_page(409, views.render_order_page(order))
        except NoteValidationError as error:
            log_rejection(error, request.template)
            # The owner check already passed in update_note; re-read through it anyway.
            order = self.service.get_customer_order(request.customer, request.order_id)
            return html_page(400, views.render_order_page(order, note or "", error.message))
        return redirect(f"/orders/{request.order_id:d}")

    # IF-5: delivery sheet -----------------------------------------------------

    def delivery_sheet(self, request: Request) -> Response:
        return html_page(200, views.render_delivery_sheet(self.service.delivery_sheet()))

    # IF-6: support view (read-only) -------------------------------------------

    def support_list(self, request: Request) -> Response:
        query = dict(parse_qsl(request.environ.get("QUERY_STRING") or "",
                               keep_blank_values=True))
        if "order_id" in query:
            entered = query["order_id"].strip()
            if re.fullmatch(r"\d{1,18}", entered):
                return redirect(f"/support/orders/{int(entered):d}")
            page = views.render_support_list(self.service.list_orders(), MSG_ORDER_ID, entered)
            return html_page(400, page)
        return html_page(200, views.render_support_list(self.service.list_orders()))

    def support_order(self, request: Request) -> Response:
        return html_page(200, views.render_support_order(self.service.get_order(request.order_id)))

    # IF-7: stand-in dispatch --------------------------------------------------

    def dispatch_list(self, request: Request) -> Response:
        """Stand-in for fulfilment (R-2): lists every order with a status selector."""
        return html_page(200, views.render_dispatch(self.service.list_orders()))

    def dispatch_status(self, request: Request) -> Response:
        """Stand-in for fulfilment (R-2): any status transition is allowed (A-3)."""
        value = request.form.get("status")
        if value not in {status.value for status in OrderStatus}:
            logger.info("request rejected reason=unknown_status route=%s", request.template)
            return html_page(400, views.render_error("Bad request", MSG_UNKNOWN_STATUS))
        self.service.set_status(request.order_id, OrderStatus(value))
        return redirect("/dispatch")


def create_app(service: OrderService) -> ShopApp:
    return ShopApp(service)


def log_rejection(error: ShopError, template: str) -> None:
    """Rule ID and route only, never the rejected text (DD-11)."""
    logger.info("request rejected error=%s rule=%s route=%s",
                type(error).__name__, error.rule or "-", template)


# Request checks -------------------------------------------------------------------

def check_same_origin(environ: dict) -> None:
    """DR-4: refuse a POST whose Origin (or, without it, Referer) is another site.

    When both headers are absent the POST is allowed (non-browser clients). An
    ``Origin: null`` (sandboxed frames, data: pages) is rejected like any other
    foreign origin. This is not a CSRF token; see shop/README.md.
    """
    expected = f"{environ.get('wsgi.url_scheme', 'http')}://{request_host(environ)}".lower()
    origin = environ.get("HTTP_ORIGIN")
    if origin is not None:
        if origin.strip().lower() != expected:
            raise RequestRejected(403, MSG_CROSS_SITE, "cross_origin")
        return
    referer = environ.get("HTTP_REFERER")
    if referer:
        parts = urlsplit(referer)
        if f"{parts.scheme}://{parts.netloc}".lower() != expected:
            raise RequestRejected(403, MSG_CROSS_SITE, "cross_origin")


def request_host(environ: dict) -> str:
    host = environ.get("HTTP_HOST")
    if host:
        return host
    return f"{environ.get('SERVER_NAME', '')}:{environ.get('SERVER_PORT', '')}"


def read_form(environ: dict) -> dict:
    """Parse a urlencoded body: at most 16 KB, UTF-8, each field at most once."""
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise RequestRejected(400, "Bad request.", "bad_content_length") from None
    if length < 0:
        raise RequestRejected(400, "Bad request.", "bad_content_length")
    if length > MAX_BODY_BYTES:
        raise RequestRejected(413, MSG_TOO_LARGE, "body_too_large")
    body = environ["wsgi.input"].read(min(length, MAX_BODY_BYTES + 1)) if length else b""
    if len(body) > MAX_BODY_BYTES:
        raise RequestRejected(413, MSG_TOO_LARGE, "body_too_large")
    try:
        text = body.decode("utf-8")
        # errors="strict": percent-encoded bytes that are not UTF-8 are refused too.
        pairs = parse_qsl(text, keep_blank_values=True, encoding="utf-8", errors="strict")
    except (UnicodeDecodeError, ValueError):
        raise RequestRejected(400, MSG_BAD_ENCODING, "bad_encoding") from None
    form: dict = {}
    for name, value in pairs:
        if name in form:
            raise RequestRejected(400, MSG_DUPLICATE_FIELD, "duplicate_field")
        form[name] = value
    return form


# Server (IT-10) -------------------------------------------------------------------

class QuietHandler(WSGIRequestHandler):
    """Silences wsgiref's own access log (DR-5): it would write the request line and
    query string to stderr. The app's metadata-only log line is the only access log."""

    def log_message(self, format, *args):  # noqa: A002 - signature of the base class
        pass


def serve(app, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Serve the app with wsgiref's single-threaded server (A-5) until interrupted."""
    with make_server(host, port, app, handler_class=QuietHandler) as server:
        logger.info("serving on http://%s:%d/signin", host, server.server_port)
        server.serve_forever()
