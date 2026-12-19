import logging
from contextlib import contextmanager

import certifi
import pymysql
import pymysql.cursors
from flask import current_app, g

logger = logging.getLogger(__name__)


def build_connect_kwargs(config):
    """Build PyMySQL connection kwargs for local MySQL or TiDB Cloud Starter (TLS)."""
    kwargs = {
        "host": config["MYSQL_HOST"],
        "port": int(config["MYSQL_PORT"]),
        "user": config["MYSQL_USER"],
        "password": config["MYSQL_PASSWORD"],
        "database": config["MYSQL_DB"],
        "charset": "utf8mb4",
        "connect_timeout": int(config.get("MYSQL_CONNECT_TIMEOUT", 5)),
        "read_timeout": int(config.get("MYSQL_READ_TIMEOUT", 15)),
        "write_timeout": int(config.get("MYSQL_WRITE_TIMEOUT", 15)),
        "autocommit": False,
        # Keep DB CURRENT_TIMESTAMP aligned with UTC application timestamps across local MySQL & TiDB Cloud.
        "init_command": "SET time_zone = '+00:00'",
    }

    if config.get("MYSQL_SSL_ENABLED"):
        ca_path = config.get("MYSQL_SSL_CA") or certifi.where()
        kwargs["ssl_ca"] = ca_path
        kwargs["ssl_verify_cert"] = True
        kwargs["ssl_verify_identity"] = True

    return kwargs


def open_connection(config=None):
    """Open a standalone PyMySQL connection (used by request lifecycle and CLI scripts)."""
    cfg = config if config is not None else current_app.config
    return pymysql.connect(**build_connect_kwargs(cfg))


def get_db_connection():
    """Return a request-scoped DB connection, reconnecting if TiDB Cloud closed an idle socket."""
    conn = g.get("db_conn")
    if conn is not None:
        try:
            conn.ping(reconnect=True)
            return conn
        except Exception as exc:
            logger.warning("Reopening stale DB connection: %s", type(exc).__name__)
            try:
                conn.close()
            except Exception:
                pass
            g.pop("db_conn", None)

    conn = open_connection(current_app.config)
    g.db_conn = conn
    return conn


def close_db_connection(_exception=None):
    """Teardown hook to close the request-scoped DB connection cleanly."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def rollback_quietly(conn):
    if conn is None:
        return
    try:
        conn.rollback()
    except Exception:
        pass


@contextmanager
def get_cursor(dictionary=False):
    """Yield a PyMySQL cursor and guarantee it closes even when an exception occurs."""
    conn = get_db_connection()
    cursor_cls = pymysql.cursors.DictCursor if dictionary else pymysql.cursors.Cursor
    cursor = conn.cursor(cursor_cls)
    try:
        yield conn, cursor
    finally:
        try:
            cursor.close()
        except Exception:
            pass


def init_db(app):
    """Register teardown cleanup for per-request database connections."""
    app.teardown_appcontext(close_db_connection)

