"""A private PostgreSQL database for mission 2: made from m2_setup.sql, deleted afterwards. Used by check_m2.py and ask_as.py.

It uses the embedded PostgreSQL (package pgserver) or, when DATABASE_URL is set, your own server: there it makes a new database with a random name
and removes it at the end, together with the kopiku_ roles that it had to create.
"""
import contextlib
import os
import secrets
import tempfile
from pathlib import Path

SETUP = Path(__file__).resolve().parent / "m2_setup.sql"


class NoPostgres(Exception):
    """PostgreSQL cannot be started. The text says what to do."""


@contextlib.contextmanager
def practice_database():
    """Yields connect(login=None): a new connection to the practice database, as its owner or logged in as `login`."""
    try:
        import psycopg
        from psycopg import sql
        from psycopg.conninfo import make_conninfo
    except ImportError:
        raise NoPostgres("The package psycopg is missing. Run:  pip install -r labs/mod-5-1/requirements.txt") from None
    url, server, folder = os.environ.get("DATABASE_URL"), None, None
    if not url:
        try:
            import pgserver
        except ImportError:
            raise NoPostgres("Mission 2 needs PostgreSQL, and none was found. Run this and follow the FIX lines:  python3 scripts/doctor.py mod-5-1") from None
        folder = tempfile.TemporaryDirectory(prefix="kpg_", ignore_cleanup_errors=True)
        server = pgserver.get_server(folder.name, cleanup_mode="stop")
        url = server.get_uri()
    name = "kopiku_m2_" + secrets.token_hex(4)
    try:
        try:
            admin = psycopg.connect(url, autocommit=True)
        except psycopg.Error as e:
            raise NoPostgres(f"PostgreSQL does not answer ({str(e).strip()[:150]}). Is the server of DATABASE_URL running?") from None
        with admin:
            def roles():
                return {r[0] for r in admin.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'kopiku\\_%'")}
            before = roles()
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            opened = []

            def connect(login=None):
                con = psycopg.connect(make_conninfo(url, dbname=name), autocommit=True)
                opened.append(con)
                if login:
                    con.execute(sql.SQL("SET SESSION AUTHORIZATION {}").format(sql.Identifier(login)))
                return con

            try:
                connect().execute(SETUP.read_text(encoding="utf-8"))
                yield connect
            finally:
                for con in opened:
                    con.close()
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
                for role in sorted(roles() - before):
                    admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))
    finally:
        if server is not None:
            server.cleanup()
            folder.cleanup()
