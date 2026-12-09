"""SHOP-151 phase 7: end-to-end check of `python -m shop` over real HTTP.

Starts the app on 127.0.0.1 and a free port, with a throw-away database under
%TEMP%, and drives it with a browser-like client: a cookie jar, forms read from the
rendered HTML and submitted with their own fields, a same-origin Origin and Referer
on every POST, and Post/Redirect/Get (a 303 is followed with a GET). The server is
stopped and the database deleted at the end, and the server's log is checked for
note and address text (NFR-3).

Run from the repository root:
    python docs/sdlc/SHOP-151/07-verify/checks/e2e_http_check.py

Exit code 0 when every check passes, 1 otherwise. Standard library only. No real
customer data: all values are made up.
"""

from __future__ import annotations

import html
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[5]
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    return bool(ok)


# Browser-like client ----------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # the client follows redirects itself, so each hop is visible


class Page:
    def __init__(self, url, status, headers, body, chain):
        self.url, self.status, self.headers, self.body, self.chain = url, status, headers, body, chain

    def forms(self):
        parser = _FormParser()
        parser.feed(self.body)
        return parser.forms

    def form(self, action):
        found = [f for f in self.forms() if f["action"] == action]
        return found


class _FormParser(HTMLParser):
    """Collects forms as a browser would submit them: named inputs, the selected option."""

    def __init__(self):
        super().__init__()
        self.forms, self._form, self._select = [], None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self._form = {"method": (a.get("method") or "get").lower(),
                          "action": a.get("action"), "fields": [], "buttons": 0}
            self.forms.append(self._form)
        elif self._form is None:
            return
        elif tag == "input" and a.get("name") is not None:
            self._form["fields"].append([a["name"], a.get("value") or ""])
        elif tag == "select" and a.get("name") is not None:
            self._select = [a["name"], None, None]  # name, first option, selected option
        elif tag == "option" and self._select is not None:
            value = a.get("value") or ""
            if self._select[1] is None:
                self._select[1] = value
            if "selected" in a:
                self._select[2] = value
        elif tag == "button":
            self._form["buttons"] += 1
            if a.get("name") is not None:
                self._form["fields"].append([a["name"], a.get("value") or ""])

    def handle_endtag(self, tag):
        if tag == "select" and self._select is not None and self._form is not None:
            name, first, selected = self._select
            self._form["fields"].append([name, selected if selected is not None else first])
            self._select = None
        elif tag == "form":
            self._form = None


class Browser:
    def __init__(self, base):
        self.base = base
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar),
                                                  _NoRedirect())
        self.current_url = None

    def _send(self, method, url, data=None, referer=None):
        headers = {"User-Agent": "shop-verify-check", "Accept": "text/html"}
        if method == "POST":
            # What a browser sends on a same-origin form post under Referrer-Policy:
            # same-origin: the real Origin and the full Referer.
            parts = urlsplit(self.base)
            headers["Origin"] = f"{parts.scheme}://{parts.netloc}"
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            if referer:
                headers["Referer"] = referer
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=10) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def _follow(self, method, url, data=None, referer=None):
        chain = []
        status, headers, raw = self._send(method, url, data, referer)
        chain.append(status)
        while status in (301, 302, 303, 307, 308):
            url = urljoin(url, headers["Location"])
            status, headers, raw = self._send("GET", url)  # PRG: the redirect is a GET
            chain.append(status)
        self.current_url = url
        return Page(url, status, headers, raw.decode("utf-8"), chain)

    def get(self, path):
        return self._follow("GET", urljoin(self.base, path))

    def submit(self, page, form, **values):
        """Submit ``form`` from ``page`` with its own fields, overriding ``values``."""
        fields = [list(pair) for pair in form["fields"]]
        for name, value in values.items():
            for pair in fields:
                if pair[0] == name:
                    pair[1] = value
        body = urlencode([tuple(pair) for pair in fields], encoding="utf-8").encode("ascii")
        url = urljoin(page.url, form["action"])
        if form["method"] == "get":
            return self._follow("GET", url + "?" + body.decode("ascii"))
        return self._follow("POST", url, body, referer=page.url)

    def raw_post(self, path, pairs, origin=None):
        """A POST that is not from a rendered form (a stale page or a crafted request)."""
        body = urlencode(pairs, encoding="utf-8").encode("ascii")
        url = urljoin(self.base, path)
        if origin is None:
            return self._follow("POST", url, body, referer=self.base + "/")
        request = urllib.request.Request(url, data=body, method="POST", headers={
            "Origin": origin, "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.opener.open(request, timeout=10) as response:
                return Page(url, response.status, response.headers, response.read().decode(), [response.status])
        except urllib.error.HTTPError as error:
            return Page(url, error.code, error.headers, error.read().decode(), [error.code])

    def cookie(self, name):
        return next((c for c in self.jar if c.name == name), None)


# Helpers ------------------------------------------------------------------------------

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def sign_in(browser, customer_id):
    page = browser.get("/signin")
    form = page.form("/signin")[0]
    return browser.submit(page, form, customer_id=customer_id)


def place(browser, address, note=None):
    page = browser.get("/orders/new")
    form = page.form("/orders")[0]
    values = {"delivery_address": address}
    if note is not None:
        values["note"] = note
    return browser.submit(page, form, **values)


def order_id_of(page):
    return int(page.url.rstrip("/").rsplit("/", 1)[1])


def dispatch(browser, order_id, status_value):
    page = browser.get("/dispatch")
    action = f"/dispatch/orders/{order_id}/status"
    form = page.form(action)[0]
    return browser.submit(page, form, status=status_value)


def support(browser, order_id):
    return browser.get(f"/support/orders/{order_id}")


def dd(page, value):
    return f"<dd>{html.escape(value, quote=True)}</dd>" in page.body


def note_forms(page, order_id):
    return page.form(f"/orders/{order_id}/note")


# The run --------------------------------------------------------------------------------

def run(base, server):
    alice, bob = Browser(base), Browser(base)
    notes_used, addresses_used = [], []

    # Sign in (IF-1), cookie attributes
    page = sign_in(alice, "cust-a")
    check("sign-in: POST /signin -> 303 -> GET /orders 200", page.chain == [303, 200], f"chain={page.chain}")
    c = alice.cookie("shop_customer")
    check("sign-in: cookie stored by the client jar", c is not None and c.value == "cust-a")
    status, headers, _ =alice._send("POST", base + "/signin",
                                     urlencode({"customer_id": "cust-a"}).encode(), base + "/signin")
    raw_cookie = headers.get("Set-Cookie", "")
    check("sign-in: cookie is HttpOnly and SameSite=Lax",
          "HttpOnly" in raw_cookie and "SameSite=Lax" in raw_cookie, raw_cookie.split(";", 1)[1].strip() if ";" in raw_cookie else raw_cookie)
    check("security headers on a page", all([
        "default-src 'none'" in (page.headers.get("Content-Security-Policy") or ""),
        page.headers.get("X-Content-Type-Options") == "nosniff",
        page.headers.get("Referrer-Policy") == "same-origin",
        page.headers.get("Content-Type") == "text/html; charset=utf-8"]),
        f"Referrer-Policy={page.headers.get('Referrer-Policy')}")
    sign_in(bob, "cust-b")

    # AC-1: place with a note
    note1, addr1 = "Side gate is open", "12 High St"
    notes_used.append(note1)
    addresses_used.append(addr1)
    page = place(alice, addr1, note1)
    check("AC-1: place with note -> 303 -> order page 200", page.chain == [303, 200], f"chain={page.chain}")
    o1 = order_id_of(page)
    check("AC-1: customer view shows the note", note1 in page.body and "Placed" in page.body)
    sup = support(alice, o1)
    check("AC-1: support view: Placed, address, note, time shown",
          dd(sup, "Placed") and dd(sup, addr1) and dd(sup, note1) and " UTC</dd>" in sup.body)
    time1 = sup.body.split(" UTC</dd>")[0].rsplit("<dd>", 1)[1]

    # AC-2: place without a note (field left empty, and only spaces)
    for label, value in (("empty", ""), ("spaces", "   ")):
        page = place(alice, "5 Low Rd", value)
        oid = order_id_of(page)
        sup = support(alice, oid)
        check(f"AC-2: place with {label} note -> No note and no time",
              page.chain == [303, 200] and dd(sup, "No note") and " UTC</dd>" not in sup.body)
    addresses_used.append("5 Low Rd")

    # AC-3: 251 at placement rejected, nothing created; 250 accepted
    before = alice.get("/support/orders").body.count('href="/support/orders/')
    page = place(alice, "7 Long Ln", "x" * 251)
    after = alice.get("/support/orders").body.count('href="/support/orders/')
    check("AC-3: 251-char note at placement -> 400 with limit and length, no order created",
          page.status == 400 and "at most 250 characters (you entered 251)" in page.body and before == after,
          f"status={page.status} orders {before}->{after}")
    n250 = ("門の横🚪" * 50) + ("a" * 50)
    page = place(alice, "7 Long Ln", n250)
    o250 = order_id_of(page)
    check("AC-3: 250-code-point note (CJK + emoji) accepted unchanged at placement",
          page.chain == [303, 200] and dd(support(alice, o250), n250))
    page = alice.get(f"/orders/{o250}")
    page = alice.submit(page, note_forms(page, o250)[0], note=n250 + "y")
    check("AC-3: 251 on update -> 400, stored note unchanged",
          page.status == 400 and "at most 250 characters (you entered 251)" in page.body
          and dd(support(alice, o250), n250), f"status={page.status}")

    # AC-6 / AC-4: view, change (with padding), then clear with the Clear form
    page = alice.get(f"/orders/{o1}")
    forms = note_forms(page, o1)
    check("AC-6: customer view shows current note and Save and Clear forms",
          note1 in page.body and len(forms) == 2)
    time.sleep(1.1)  # the views show seconds; let the clock move
    page = alice.submit(page, forms[0], note="  Leave with number 12  ")
    notes_used.append("Leave with number 12")
    sup = support(alice, o1)
    time2 = sup.body.split(" UTC</dd>")[0].rsplit("<dd>", 1)[1]
    check("AC-4/AC-6: change with padding -> 303, stored trimmed, time advanced",
          page.chain == [303, 200] and dd(sup, "Leave with number 12") and time2 > time1,
          f"{time1} -> {time2}")

    # AC-5: control character (a tab can be pasted into a text field)
    page = alice.get(f"/orders/{o1}")
    page = alice.submit(page, note_forms(page, o1)[0], note="Leave\twith number 12")
    check("AC-5: note with a tab -> 400 with the single-line message, note unchanged",
          page.status == 400 and "single line of text" in page.body
          and dd(support(alice, o1), "Leave with number 12"), f"status={page.status}")
    page = alice.raw_post(f"/orders/{o1}/note", [("note", "Leave\nwith")])
    check("AC-5: crafted note with a line break -> 400, note unchanged",
          page.status == 400 and dd(support(alice, o1), "Leave with number 12"))

    time.sleep(1.1)
    page = alice.get(f"/orders/{o1}")
    page = alice.submit(page, note_forms(page, o1)[1])  # the Clear form, as rendered
    sup = support(alice, o1)
    time3 = sup.body.split(" UTC</dd>")[0].rsplit("<dd>", 1)[1] if " UTC</dd>" in sup.body else ""
    check("AC-6: Clear form -> 303, no note, time advanced again",
          page.chain == [303, 200] and dd(sup, "No note") and time3 > time2, f"{time2} -> {time3}")

    # AC-11: markup note saved, stored exactly
    markup = '<script>alert(1)</script> & "gate"'
    notes_used.append("alert(1)")
    page = alice.get(f"/orders/{o1}")
    page = alice.submit(page, note_forms(page, o1)[0], note=markup)
    escaped = html.escape(markup, quote=True)
    check("AC-11: markup note accepted, customer view shows it escaped, no raw <script",
          page.chain == [303, 200] and escaped in page.body and "<script" not in page.body)
    sup = support(alice, o1)
    check("AC-11/AC-10: support view shows it escaped, no raw <script", dd(sup, markup) and "<script" not in sup.body)

    # AC-8: customer B
    view = bob.get(f"/orders/{o1}")
    check("AC-8: customer B GET -> 403 without the note or address",
          view.status == 403 and "alert(1)" not in view.body and addr1 not in view.body, f"status={view.status}")
    page = bob.raw_post(f"/orders/{o1}/note", [("note", "Bob was here")])
    check("AC-8: customer B POST note -> 403, no note, address or status in body, note unchanged",
          page.status == 403 and "alert(1)" not in page.body and addr1 not in page.body
          and "Placed" not in page.body and dd(support(alice, o1), markup), f"status={page.status}")
    page = alice.raw_post("/orders/999999/note", [("note", "Side gate")])
    check("error case: note change on a missing order -> 404 'not found'",
          page.status == 404 and "not found" in page.body.lower(), f"status={page.status}")

    # AC-12: any language, then other orders for the sheet
    intl = "門の横 🚪 Côté jardin"
    page = place(alice, "9 Rue Haute", None)
    o_intl = order_id_of(page)
    page = alice.submit(page, note_forms(page, o_intl)[0], note=intl)
    check("AC-12: note in several scripts saved, customer view unchanged",
          page.chain == [303, 200] and intl in page.body)
    check("AC-12: support view unchanged", dd(support(alice, o_intl), intl))
    page = place(alice, "2 Second St", None)
    o_none = order_id_of(page)
    page = place(alice, "3 Third St", "Ring twice")
    o_placed = order_id_of(page)
    notes_used += [intl, "Ring twice"]
    addresses_used += ["9 Rue Haute", "2 Second St", "3 Third St"]

    # AC-9 empty sheet before anything is dispatched
    sheet = alice.get("/delivery-sheet")
    check("AC-9: no order out for delivery -> 'No orders out for delivery.'",
          sheet.status == 200 and "No orders out for delivery." in sheet.body)

    # Dispatch (IF-7) with the rendered form
    for oid in (o1, o_intl, o_none):
        page = dispatch(alice, oid, "out_for_delivery")
        check(f"FR-11: dispatch order {oid} to Out for delivery -> 303 -> /dispatch 200",
              page.chain == [303, 200], f"chain={page.chain}")

    # AC-7: read-only once out for delivery
    page = alice.get(f"/orders/{o1}")
    check("AC-7: customer page has no note form once Out for delivery",
          page.status == 200 and note_forms(page, o1) == [] and escaped in page.body)
    before_sup = support(alice, o1).body
    for label, value in (("change", "Leave with number 12"), ("clear", ""), ("invalid 251", "x" * 251)):
        res = alice.raw_post(f"/orders/{o1}/note", [("note", value)])
        check(f"AC-7: {label} after dispatch -> 409 'no longer be changed ... Out for delivery'",
              res.status == 409 and "no longer be changed" in res.body and "Out for delivery" in res.body,
              f"status={res.status}")
    check("AC-7: note and last-changed time unchanged after the rejected attempts",
          support(alice, o1).body == before_sup)

    # AC-9 / AC-11 / AC-12: delivery sheet
    sheet = alice.get("/delivery-sheet")
    check("AC-9: sheet lists order 1 with address and escaped note",
          f"<td>{o1}</td><td>{html.escape(addr1)}</td><td>{escaped}</td>" in sheet.body)
    check("AC-9: sheet lists the no-note order with 'No note'",
          f"<td>{o_none}</td><td>2 Second St</td><td>No note</td>" in sheet.body)
    check("AC-9: sheet does not list the Placed order", "Ring twice" not in sheet.body
          and f"<td>{o_placed}</td>" not in sheet.body and "No orders out for delivery." not in sheet.body)
    check("AC-11: sheet has no raw <script and has the CSP",
          "<script" not in sheet.body and "default-src 'none'" in sheet.headers.get("Content-Security-Policy", ""))
    check("AC-12: sheet shows the multi-script note unchanged", intl in sheet.body)
    sup = support(alice, o1)
    check("AC-10: support view read-only: no POST form, no /note link, status Out for delivery",
          [f for f in sup.forms() if f["method"] == "post"] == [] and "/note" not in sup.body
          and dd(sup, "Out for delivery"))

    # DR-4 / CR-1: what a browser must not be able to do
    res = alice.raw_post(f"/dispatch/orders/{o_placed}/status", [("status", "cancelled")], origin="http://evil.example")
    check("DR-4: cross-site POST (foreign Origin) -> 403", res.status == 403)
    res = alice.raw_post(f"/dispatch/orders/{o_placed}/status", [("status", "cancelled")], origin="null")
    check("DR-4: Origin: null -> 403", res.status == 403)

    # NFR-4 over HTTP: note save timing, and a 500-order sheet
    o_t = order_id_of(place(alice, "1 Timing Rd", "t"))
    saves = []
    for i in range(30):
        started = time.perf_counter()
        status, _, _ = alice._send("POST", f"{base}/orders/{o_t}/note",
                                   urlencode({"note": f"Timing note {i}"}).encode(), base + "/")
        saves.append((time.perf_counter() - started) * 1000)
        assert status == 303, status
    addresses_used.append("1 Timing Rd")
    created = 0
    for i in range(500 - 3):  # three orders are already out for delivery
        status, headers, _ = alice._send("POST", f"{base}/orders",
                                         urlencode({"delivery_address": f"{i} Bulk St", "note": f"Bulk {i} <b>&</b> 門"}).encode(), base + "/")
        oid = int(headers["Location"].rsplit("/", 1)[1])
        status2, _, _ = alice._send("POST", f"{base}/dispatch/orders/{oid}/status",
                                    urlencode({"status": "out_for_delivery"}).encode(), base + "/")
        created += status == 303 and status2 == 303
    sheets = []
    for _ in range(10):
        started = time.perf_counter()
        status, _, raw = alice._send("GET", f"{base}/delivery-sheet")
        sheets.append((time.perf_counter() - started) * 1000)
    rows = raw.decode("utf-8").count("<tr><td>")
    p95 = lambda xs: sorted(xs)[max(0, int(round(0.95 * len(xs))) - 1)]
    check("NFR-4: note save over HTTP (30 runs) under 200 ms",
          max(saves) < 200, f"median={statistics.median(saves):.1f} ms p95={p95(saves):.1f} ms max={max(saves):.1f} ms")
    check("NFR-4: 500-order delivery sheet over HTTP (10 runs) under 1 s",
          rows == 500 and created == 497 and max(sheets) < 1000,
          f"rows={rows} median={statistics.median(sheets):.1f} ms p95={p95(sheets):.1f} ms max={max(sheets):.1f} ms")

    # NFR-2: the server process's TCP connections (Windows netstat, while it runs)
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=30).stdout
        mine = [line.split() for line in out.splitlines() if line.strip().endswith(f" {server.pid}")]
        remote = [cols[2] for cols in mine if len(cols) >= 5]
        foreign = [r for r in remote if not (r.startswith("127.0.0.1:") or r.startswith("0.0.0.0:") or r.startswith("[::]"))]
        check("NFR-2: server process has no connection to a non-loopback address", foreign == [],
              f"{len(mine)} socket(s): {sorted(set(cols[3] for cols in mine))}")
    except (OSError, subprocess.SubprocessError) as error:
        check("NFR-2: netstat snapshot", False, f"netstat not available: {error}")

    return notes_used, addresses_used


def main():
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    workdir = Path(tempfile.mkdtemp(prefix="shop151-verify-"))  # under %TEMP%
    db = workdir / "shop.sqlite3"
    log_path = workdir / "server.log"
    log = open(log_path, "wb")
    server = subprocess.Popen([sys.executable, "-m", "shop", "--host", "127.0.0.1", "--port", str(port),
                               "--db", str(db)], cwd=REPO_ROOT, stdout=log, stderr=log)
    notes, addresses = [], []
    try:
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.1)
        check("server: python -m shop started on 127.0.0.1 with a %TEMP% database", server.poll() is None,
              f"port={port}")
        notes, addresses = run(base, server)
    except Exception as error:  # report, then stop the server
        check("run completed without an exception", False, f"{type(error).__name__}: {error}")
    finally:
        server.terminate()
        server.wait(timeout=10)
        log.close()
        check("server: stopped", server.poll() is not None)
    text = log_path.read_text(encoding="utf-8", errors="replace")
    leaked = [s for s in notes + addresses + ["Timing note", "Bulk", "Bob was here"] if s in text]
    lines = text.count("\n")
    check("NFR-3: server log has no note or address text", leaked == [] and "request method=" in text,
          f"{lines} log lines, leaked={leaked}")
    check("DR-5: no wsgiref access-log lines ('\"GET /' or '\"POST /')",
          '"GET /' not in text and '"POST /' not in text)
    shutil.rmtree(workdir, ignore_errors=True)
    check("cleanup: temporary database folder removed", not workdir.exists())
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
