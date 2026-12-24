#!/usr/bin/env python3
"""Mission 2: run one query as one of KopiKu's people and see what the database answers.

    python3 labs/mod-5-1/ask_as.py ~/bigco kopiku_ani "SELECT COUNT(*) FROM sales.sales"           # with your grants.sql
    python3 labs/mod-5-1/ask_as.py ~/bigco kopiku_ani "SELECT COUNT(*) FROM sales.sales" --today   # with the rights of today, without your file

People: kopiku_robot (loader), kopiku_dewi (analyst), kopiku_sari (support), kopiku_ani and kopiku_budi (managers), owner (sees everything).
Each call builds a new practice database and throws it away, so you cannot break anything.
"""
import argparse
import sys
from pathlib import Path

from m2_db import NoPostgres, practice_database


def main():
    ap = argparse.ArgumentParser(description="Run one query as one of KopiKu's people")
    ap.add_argument("workspace")
    ap.add_argument("login", choices=["kopiku_robot", "kopiku_dewi", "kopiku_sari", "kopiku_ani", "kopiku_budi", "owner"])
    ap.add_argument("query")
    ap.add_argument("--today", action="store_true", help="do not run grants.sql: show the rights of today")
    args = ap.parse_args()
    grants = Path(args.workspace).expanduser() / "m2" / "grants.sql"
    if not args.today and not grants.is_file():
        print(f"{grants} does not exist. Copy labs/mod-5-1/starter/m2 into your workspace first")
        return 1
    try:
        with practice_database() as connect:
            import psycopg
            if not args.today:
                try:
                    connect().execute(grants.read_text(encoding="utf-8"))
                except psycopg.Error as e:
                    print(f"Your grants.sql stops with an error: {e}")
                    return 1
            try:
                cur = connect(None if args.login == "owner" else args.login).execute(args.query)
            except psycopg.Error as e:
                print(f"{args.login} gets: {type(e).__name__}: {str(e).strip()}")
                return 0
            if cur.description is None:
                print(f"{args.login}: done, {cur.rowcount} row(s) changed (in the practice database only)")
                return 0
            rows = cur.fetchall()
            print(" | ".join(c.name for c in cur.description))
            for row in rows[:20]:
                print(" | ".join(str(v) for v in row))
            print(f"({len(rows)} row{'' if len(rows) == 1 else 's'}{', the first 20 are shown' if len(rows) > 20 else ''})")
    except NoPostgres as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
