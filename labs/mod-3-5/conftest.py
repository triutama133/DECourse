"""If the embedded PostgreSQL is missing (Python 3.14 has no build of it) and DATABASE_URL is not set, say in plain
words what to do, instead of `ModuleNotFoundError: No module named 'pgserver'`."""
import os
import sys
import types

if not os.environ.get("DATABASE_URL"):
    try:
        import pgserver  # noqa: F401
    except ImportError:
        import pytest

        def get_server(*_args, **_kwargs):
            pytest.fail(
                "This lab needs PostgreSQL, and none was found. Your code is not the problem.\n"
                "Run this and follow the FIX lines:  python3 scripts/doctor.py %s" % MODULE, pytrace=False)

        MODULE = "mod-3-5"
        sys.modules["pgserver"] = types.SimpleNamespace(get_server=get_server)
