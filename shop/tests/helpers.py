"""Test doubles and helpers: a steppable clock, a temporary store and in-process WSGI calls.

Temporary databases live in ``tempfile.TemporaryDirectory()`` (under %TEMP% on
Windows, outside the OneDrive-synced project folder). Stores are always closed
before their folder is removed, because Windows cannot delete an open SQLite file.
"""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterator, NamedTuple
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults

from shop.store import OrderStore

START_TIME = datetime(2026, 12, 1, 9, 0, 0, 123456, tzinfo=timezone.utc)


class FakeClock:
    """A clock for the service. ``advance()`` moves it; ``auto_step`` adds 1 s after each read."""

    def __init__(self, start: datetime = START_TIME, auto_step: bool = False) -> None:
        self.now = start
        self.auto_step = auto_step

    def __call__(self) -> datetime:
        current = self.now
        if self.auto_step:
            self.now += timedelta(seconds=1)
        return current

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@contextlib.contextmanager
def temp_store() -> Iterator[OrderStore]:
    """Yield an OrderStore on a temporary file, closed before the folder is deleted."""
    with tempfile.TemporaryDirectory() as folder:
        store = OrderStore(Path(folder) / "shop.sqlite3")
        try:
            yield store
        finally:
            store.close()


class AppTestCase(unittest.TestCase):
    """Base class: a temp store, a FakeClock, the service and the WSGI app."""

    def setUp(self) -> None:
        from shop.service import OrderService
        from shop.web import create_app

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = OrderStore(Path(folder.name) / "shop.sqlite3")
        self.addCleanup(self.store.close)  # cleanups run last-in first-out: close first
        self.clock = FakeClock()
        self.service = OrderService(self.store, self.clock)
        self.app = create_app(self.service)


class Result(NamedTuple):
    status: int
    headers: list
    body: str

    def header(self, name: str) -> str | None:
        for key, value in self.headers:
            if key.lower() == name.lower():
                return value
        return None

    def header_values(self, name: str) -> list[str]:
        return [value for key, value in self.headers if key.lower() == name.lower()]


SAME_ORIGIN = "http://127.0.0.1:8000"


def call(app, method: str, path: str, form=None, cookie: str | None = None,
         headers: dict | None = None, body: bytes | None = None,
         origin: str | None = SAME_ORIGIN) -> Result:
    """Call a WSGI app in process (no sockets). ``form`` is a dict or a list of pairs.

    A POST carries ``Origin: <origin>`` like a browser's same-origin form post (CR-1);
    pass ``origin=None`` to send no Origin header (non-browser client). An
    ``HTTP_ORIGIN`` in ``headers`` overrides it.
    """
    path, _, query = path.partition("?")
    if form is not None:
        body = urlencode(form, encoding="utf-8").encode("ascii")
    body = body or b""
    environ: dict = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "wsgi.input": io.BytesIO(body),
        "CONTENT_LENGTH": str(len(body)),
        "HTTP_HOST": "127.0.0.1:8000",
    }
    if method == "POST":
        environ["CONTENT_TYPE"] = "application/x-www-form-urlencoded"
        if origin is not None:
            environ["HTTP_ORIGIN"] = origin
    if cookie is not None:
        environ["HTTP_COOKIE"] = cookie
    for name, value in (headers or {}).items():
        environ[name] = value
    setup_testing_defaults(environ)
    captured: dict = {}

    def start_response(status, response_headers, exc_info=None):
        captured["status"] = int(status.split(" ", 1)[0])
        captured["headers"] = list(response_headers)

    chunks = app(environ, start_response)
    raw = b"".join(chunks)
    return Result(captured["status"], captured["headers"], raw.decode("utf-8"))


def customer_cookie(customer_id: str) -> str:
    return f"shop_customer={customer_id}"


class FormParser(HTMLParser):
    """Collects every form on a page with its method, action and named fields."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self._current: dict | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "form":
            self._current = {
                "method": (attributes.get("method") or "get").lower(),
                "action": attributes.get("action"),
                "fields": [],
            }
            self.forms.append(self._current)
        elif tag in ("input", "button", "select", "textarea") and self._current is not None:
            if attributes.get("name") is not None:
                self._current["fields"].append((attributes["name"], attributes.get("value") or ""))

    def handle_endtag(self, tag):
        if tag == "form":
            self._current = None


def parse_forms(page: str) -> list[dict]:
    parser = FormParser()
    parser.feed(page)
    parser.close()
    return parser.forms
