"""Module 2.5, lesson 13: a small data catalog, made from what the database already knows.

    python3 labs/shared/shopgen.py --out data        # only if data/ does not exist yet
    python3 labs/tryit/mini_catalog.py               # the list of what is missing
    python3 labs/tryit/mini_catalog.py revenue       # search

It also writes the catalog as a web page: catalog.html in the folder where you are. Open it in your browser.
catalog.json is the same for other programs (see big_catalog.py).
"""
import html
import json
import re
import sys

import duckdb

con = duckdb.connect()

# 1. the warehouse: three tables from the shop, and two that were built from them
for name in ("customers", "orders", "products"):
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('data/{name}.csv', all_varchar = true)")
con.execute("""CREATE TABLE mart_daily_revenue AS
    SELECT left(order_ts, 10) AS order_date, count(*) AS orders, sum(TRY_CAST(total_idr AS BIGINT))::BIGINT AS revenue_idr
    FROM orders GROUP BY 1""")
con.execute("CREATE TABLE tmp_rina_test AS SELECT * FROM customers")

# 2. what people know: a comment on the table (JSON) or on a column. Add yours here.
con.execute("""COMMENT ON TABLE orders IS
    '{"about": "One row per order from the web shop, as delivered. Not cleaned.", "owner": "team-shop"}'""")
con.execute("""COMMENT ON TABLE mart_daily_revenue IS
    '{"about": "One row per day. Revenue in rupiah, cancelled orders included.", "owner": "team-data"}'""")
con.execute("COMMENT ON COLUMN customers.email IS 'personal data'")

# 3. what is built from what (dbt and the orchestrator know this in a real company)
BUILT_FROM = {"mart_daily_revenue": ["orders"], "tmp_rina_test": ["customers"]}

# 4. the crawler: read tables, columns, row counts and comments from the database itself
catalog = {}
for table, rows, comment in con.execute(
        "SELECT table_name, estimated_size, comment FROM duckdb_tables() ORDER BY table_name").fetchall():
    catalog[table] = {"rows": rows, "about": "", "owner": "", **json.loads(comment or "{}"), "columns": {}}
for table, column, kind, comment in con.execute(
        "SELECT table_name, column_name, data_type, comment FROM duckdb_columns() ORDER BY table_name, column_index").fetchall():
    if table in catalog:
        catalog[table]["columns"][column] = (kind, comment or "")

PERSONAL = re.compile(r"name|email|phone|address|birth", re.I)


def gaps(table):
    entry, found = catalog[table], []
    if not entry["about"]:
        found.append("no description")
    if not entry["owner"]:
        found.append("no owner")
    for column, (_, comment) in entry["columns"].items():
        if PERSONAL.search(column) and not comment:
            found.append(f"{column}: personal data?")
    return found


word = " ".join(sys.argv[1:]).lower()
if word:
    for table, entry in catalog.items():
        if word in " ".join([table, entry["about"], *entry["columns"]]).lower():
            print(f"{table}  ({entry['rows']} rows, owner: {entry['owner'] or '?'})\n   {entry['about'] or 'no description'}")
else:
    for table in catalog:
        print(f"{table:<20} {', '.join(gaps(table)) or 'complete'}")
    ready = sum(not gaps(t) for t in catalog)
    print(f"\n{ready} of {len(catalog)} tables are complete")

# 5. the same for other programs, and as a page with a search box
with open("catalog.json", "w", encoding="utf-8") as f:
    json.dump({t: {**e, "built_from": BUILT_FROM.get(t, [])} for t, e in catalog.items()}, f, indent=1)
cards = "".join(
    f"<section><h2>{html.escape(t)}</h2><p>{html.escape(e['about'] or 'No description')}</p>"
    f"<p><b>Owner:</b> {html.escape(e['owner'] or '?')} &nbsp; <b>Rows:</b> {e['rows']} &nbsp; "
    f"<b>Built from:</b> {', '.join(BUILT_FROM.get(t, [])) or 'a source system'}</p>"
    f"<p>{', '.join(html.escape(c) for c in e['columns'])}</p><p class=gap>{html.escape(', '.join(gaps(t)))}</p></section>"
    for t, e in catalog.items())
with open("catalog.html", "w", encoding="utf-8") as f:
    f.write(f"""<!doctype html><meta charset=utf-8><title>KopiKu data catalog</title>
<style>body{{font:16px system-ui;max-width:50rem;margin:2rem auto;padding:0 1rem}}section{{border:1px solid #ccc;border-radius:8px;
padding:0 1rem;margin:1rem 0}}input{{font:inherit;padding:.5rem;width:100%;box-sizing:border-box}}.gap{{color:#b00020}}</style>
<h1>KopiKu data catalog</h1><input placeholder="Search a table, a column or a word" oninput="for (const s of
document.querySelectorAll('section')) s.hidden = !s.textContent.toLowerCase().includes(this.value.toLowerCase())">{cards}""")
