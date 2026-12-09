"""IT-10: entry point, database path (DR-7) and server logging (DR-5, NFR-2, NFR-3)."""

import contextlib
import io
import logging
import os
import tempfile
import unittest
from pathlib import Path

import shop
from shop.__main__ import DB_ENV_VAR, build_parser, default_db_path, resolve_db_path
from shop.web import QuietHandler


class DbPathTest(unittest.TestCase):
    def test_dr7_precedence_cli_env_default(self):
        """DR-7: --db over SHOP_DB_PATH over the package default."""
        env = {DB_ENV_VAR: "from-env.sqlite3"}
        self.assertEqual(resolve_db_path("cli.sqlite3", env), Path("cli.sqlite3"))
        self.assertEqual(resolve_db_path(None, env), Path("from-env.sqlite3"))
        self.assertEqual(resolve_db_path(None, {}), default_db_path())
        self.assertEqual(resolve_db_path(None, {DB_ENV_VAR: ""}), default_db_path())

    def test_dr7_default_under_package_whatever_the_cwd(self):
        """DR-7: the default never depends on the working directory."""
        package = Path(shop.__file__).resolve().parent
        before = os.getcwd()
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                path = resolve_db_path(None, {})
            finally:
                os.chdir(before)
        self.assertEqual(path, package / "var" / "shop.sqlite3")
        self.assertTrue(path.is_absolute())


class ParserTest(unittest.TestCase):
    def test_nfr2_default_host_is_localhost(self):
        """NFR-2, A-5: binds to 127.0.0.1 by default."""
        args = build_parser().parse_args([])
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8000)
        self.assertIsNone(args.db)


class QuietHandlerTest(unittest.TestCase):
    def test_dr5_handler_log_message_silent(self):
        """DR-5, NFR-3: wsgiref's access log line never reaches stderr or the shop logger."""
        handler = object.__new__(QuietHandler)  # no socket needed
        sentinel = "SENTINEL-note-text-in-request-line"
        stderr = io.StringIO()
        logger = logging.getLogger("shop")
        with contextlib.redirect_stderr(stderr):
            with self.assertLogs(logger, logging.DEBUG) as captured:
                logger.debug("marker")  # assertLogs needs at least one record
                handler.log_message('"%s" %s %s', f"GET /?q={sentinel} HTTP/1.1", "200", "-")
                handler.log_error("code %d, message %s", 400, sentinel)
        self.assertNotIn(sentinel, stderr.getvalue())
        self.assertNotIn(sentinel, "\n".join(captured.output))


if __name__ == "__main__":
    unittest.main()
