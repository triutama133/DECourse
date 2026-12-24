"""Clean up after the lab tests. pytest reads this file by itself; you never need to run or change it.

Some labs make a copy of the KopiKu data or a small PostgreSQL in your computer's temporary folder (13 to 55 MB for each
run). This file remembers the folders that this one test run made, and deletes them when Python stops.
It never touches anything else: not your code, and not the folders of another test run.
"""
import atexit
import os
import shutil
import tempfile

PREFIXES = ("kopiku_", "rag_pg_", "cdc_pg_")
_made = []
_mkdtemp = tempfile.mkdtemp


def _remembering_mkdtemp(suffix=None, prefix=None, dir=None):
    path = _mkdtemp(suffix, prefix, dir)
    if prefix in PREFIXES:
        _made.append(path)
    return path


def _clean_up():
    for path in _made:
        if not os.path.exists(os.path.join(path, "postmaster.pid")):   # a PostgreSQL that still runs keeps its files
            shutil.rmtree(path, ignore_errors=True)


tempfile.mkdtemp = _remembering_mkdtemp
atexit.register(_clean_up)   # registered first, so it runs last: PostgreSQL has stopped by then
