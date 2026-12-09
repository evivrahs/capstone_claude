# shop: delivery notes on orders (SHOP-151)

A small stand-in shop that lets a customer add, change or clear a delivery note on
an order while it is Placed. Drivers see the notes on a delivery sheet, and support
sees them on a read-only order view. It is built with the Python standard library
only (Python 3.10 or newer): a WSGI app served by `wsgiref` with a local SQLite file.

**Not for deployment.** Sign-in, dispatch, support and the delivery sheet are
stand-ins for local testing (see "Stand-ins" below).

## Run the app

From the repository root:

```
python -m shop [--host 127.0.0.1] [--port 8000] [--db PATH]
```

Then open <http://127.0.0.1:8000/signin>, sign in with any customer ID (1 to 64
letters, digits, `-` or `_`), and place an order. Stop the server with Ctrl+C.

- The server binds to `127.0.0.1` by default, so it isn't reachable from the network.
- Use the same host name in the browser as the server prints (`127.0.0.1`, not
  `localhost`). Form posts from another origin are refused (see "Security").

### Where the database is

The SQLite file is chosen in this order:

1. `--db PATH`
2. the `SHOP_DB_PATH` environment variable
3. `shop/var/shop.sqlite3`, inside the package folder. This doesn't depend on the
   folder you run the command from.

The folder is created if it doesn't exist, and the schema is created on first start.
`shop/var/` is git-ignored.

If the repository is in a folder synced by OneDrive (or a similar service), put the
database outside it, because syncing can lock the file mid-write. For example, on
Windows:

```
python -m shop --db "%TEMP%\shop.sqlite3"
```

To start again from an empty shop, stop the server and delete the database file.

## Run the tests

From the repository root:

```
python -m unittest discover -s shop/tests -t .
```

The repository's own command, `python -m unittest discover tests`, runs the
pipeline's tests only and does **not** include `shop/`. Run both.

The tests need no network, no server and no setup. They use temporary SQLite files
(in the system temp folder), a fake clock and in-process WSGI calls.

## Stand-ins

| Stand-in | What it does | Replaced by |
| --- | --- | --- |
| Sign-in (`/signin`, `shop/identity.py`) | Stores any well-formed customer ID in an `HttpOnly`, `SameSite=Lax` cookie. No password: anyone can be any customer. | A real sign-in story |
| Dispatch (`/dispatch`) | Lets anyone set any order to any status. | Real fulfilment |
| Support view (`/support/orders`) and delivery sheet (`/delivery-sheet`) | Open to anyone, no login. Read-only. | Staff sign-in |

## Security

- Notes are stored exactly as entered (after trimming) and escaped whenever they are
  shown. Pages are sent with a Content-Security-Policy that allows no scripts.
- A POST whose `Origin` header (or, without it, `Referer` header) names another site
  (including `Origin: null`) is refused with 403. Pages are sent with
  `Referrer-Policy: same-origin`, so the browser keeps the real `Origin` on the
  app's own form posts; `no-referrer` would turn it into `null` and every form would
  be refused. There is **no CSRF token**: requests without either header
  (for example from scripts) are accepted.
- Notes and addresses are never written to the logs, and never put in URLs. The log
  has one line per request: method, route, status and duration.

## Layout

| Module | Role |
| --- | --- |
| `notes.py` | Note validation (BR-1 to BR-5, BR-9) |
| `models.py`, `errors.py` | Order record, statuses and typed errors |
| `store.py` | SQLite schema and queries |
| `service.py` | Use cases and the rules BR-6 to BR-8 |
| `identity.py` | Stand-in customer cookie |
| `views.py` | HTML pages; every value is escaped |
| `web.py`, `__main__.py` | WSGI app, routes and the `python -m shop` entry point |
| `tests/` | Unit, web, acceptance (AC-1 to AC-12) and NFR tests |
