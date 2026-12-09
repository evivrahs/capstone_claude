"""Entry point: ``python -m shop [--host 127.0.0.1] [--port 8000] [--db PATH]``.

The database path is ``--db``, else ``SHOP_DB_PATH``, else ``var/shop.sqlite3``
inside the package folder, whatever the working directory is (DR-7).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import shop
from shop.service import OrderService
from shop.store import OrderStore
from shop.web import create_app, serve

DB_ENV_VAR = "SHOP_DB_PATH"
logger = logging.getLogger("shop")


def default_db_path() -> Path:
    return Path(shop.__file__).resolve().parent / "var" / "shop.sqlite3"


def resolve_db_path(cli_value: str | None, environ=os.environ) -> Path:
    """``--db`` over ``SHOP_DB_PATH`` over the package default (DR-7)."""
    if cli_value:
        return Path(cli_value)
    if environ.get(DB_ENV_VAR):
        return Path(environ[DB_ENV_VAR])
    return default_db_path()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m shop",
        description="Stand-in shop for SHOP-151 (local testing only, not for deployment).")
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to bind (default 127.0.0.1, local only)")
    parser.add_argument("--port", type=int, default=8000, help="port (default 8000)")
    parser.add_argument("--db", default=None,
                        help=f"SQLite file (default: ${DB_ENV_VAR} or shop/var/shop.sqlite3)")
    return parser


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging()
    db_path = resolve_db_path(args.db)
    logger.info("database path %s", db_path)  # a file path, not personal data
    store = OrderStore(db_path)
    try:
        serve(create_app(OrderService(store)), args.host, args.port)
    except KeyboardInterrupt:
        logger.info("stopped")
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
