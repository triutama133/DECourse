"""The checks of mission 2 (control who sees what). Run them with check.py --mission 2."""
from m2_db import NoPostgres, practice_database

TITLE = "control who sees what"
FILES = ["grants.sql"]
HINTS = [
    "Close first, open second. Write REVOKE for everything in m2_setup.sql that is open today, run the checker, and then open one group at a time. "
    "A role needs two rights to read a table: USAGE on the schema and SELECT on the table.",
    "Rule 2 has three parts: REVOKE ALL ON ALL TABLES IN SCHEMA ... FROM PUBLIC (and from the person with the leftover right), REVOKE ALL ON SCHEMA ..., and "
    "ALTER DEFAULT PRIVILEGES IN SCHEMA ... REVOKE ALL ON TABLES FROM PUBLIC. Rule 5 is GRANT SELECT (column, column) ON table TO group.",
    "Rule 6: ALTER TABLE sales.sales ENABLE ROW LEVEL SECURITY; then CREATE POLICY ... FOR SELECT TO kopiku_manager USING (store_id IN (SELECT store_id FROM "
    "sales.store_managers WHERE login = current_user)). From that moment every other group needs a policy too: USING (true) for the analyst, "
    "FOR INSERT ... WITH CHECK (true) for the loader. DROP POLICY IF EXISTS before each CREATE POLICY makes the file safe to run twice.",
]

ROBOT, DEWI, SARI, ANI, BUDI = "kopiku_robot", "kopiku_dewi", "kopiku_sari", "kopiku_ani", "kopiku_budi"
PEOPLE = [ROBOT, DEWI, SARI, ANI, BUDI]
NEW_SALE = "INSERT INTO sales.sales VALUES (900001, 5, 7, '2026-03-02 08:00', 25000)"
NEW_CUSTOMER = "INSERT INTO crm.customers VALUES (900001, 'Customer X', '+62800000000', 'x@example.com', '1990-01-01', 'Jakarta')"
READ_CUSTOMERS = "SELECT customer_id, email FROM crm.customers"


def ask(connect, login, query):
    """The rows (or the number of changed rows) that `login` gets, 'DENIED' without the right, or 'ERROR ...'. Nothing is kept: every query is rolled back."""
    import psycopg
    con = connect(login)
    try:
        con.autocommit = False
        cur = con.execute(query)
        return [tuple(r) for r in cur.fetchall()] if cur.description else cur.rowcount
    except psycopg.errors.InsufficientPrivilege:      # "permission denied", and also a row that a policy refuses
        return "DENIED"
    except (psycopg.errors.ObjectNotInPrerequisiteState, psycopg.errors.FeatureNotSupported):      # "cannot update view": not possible for anybody
        return "DENIED"
    except psycopg.Error as e:
        return f"ERROR {type(e).__name__}: {str(e).splitlines()[0]}"
    finally:
        con.close()


def rights(connect):
    """Every right on the three schemas, their tables, columns and policies, as text: to compare two runs and to find PUBLIC and persons."""
    con = connect()
    try:
        return con.execute("""
            WITH acl AS (
                SELECT 'schema ' || nspname AS thing, nspacl AS a, nspowner AS o FROM pg_namespace WHERE nspname IN ('crm', 'sales', 'mart')
                UNION ALL SELECT n.nspname || '.' || c.relname, c.relacl, c.relowner FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname IN ('crm', 'sales', 'mart') AND c.relkind IN ('r', 'v', 'm')
                UNION ALL SELECT n.nspname || '.' || c.relname || '.' || t.attname, t.attacl, c.relowner FROM pg_attribute t JOIN pg_class c ON c.oid = t.attrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname IN ('crm', 'sales', 'mart') AND t.attacl IS NOT NULL
                UNION ALL SELECT 'new objects in ' || COALESCE(n.nspname, 'any schema'), d.defaclacl, d.defaclrole FROM pg_default_acl d LEFT JOIN pg_namespace n ON n.oid = d.defaclnamespace)
            SELECT thing, CASE WHEN x.grantee = 0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END AS who, x.privilege_type
            FROM acl, aclexplode(acl.a) AS x WHERE x.grantee <> acl.o
            UNION ALL SELECT 'policy on ' || schemaname || '.' || tablename, policyname || ' ' || roles::text, cmd || ' ' || COALESCE(qual, '') || ' ' || COALESCE(with_check, '') FROM pg_policies
            ORDER BY 1, 2, 3""").fetchall()
    finally:
        con.close()


def run(check, code, tmp, data):
    grants = (code / "grants.sql").read_text(encoding="utf-8")
    try:
        with practice_database() as connect:
            examine(check, connect, grants)
    except NoPostgres as e:
        check("PostgreSQL is ready", False, str(e))


def examine(check, connect, grants):
    import psycopg
    from psycopg import sql
    owner = connect()

    def apply():
        con = connect()
        try:
            con.execute(grants)
            return ""
        except psycopg.Error as e:
            return str(e).strip().replace("\n", " ")[:300]
        finally:
            con.close()

    error = apply()
    if not check("your grants.sql runs without an error", not error, error):
        return
    first = rights(connect)
    error = apply()
    check("rule 1: it runs a second time and changes nothing", not error and rights(connect) == first,
          error or "the rights are different after the second run")

    people = sorted({f"{who}: {what} on {thing}" for thing, who, what in first if who in PEOPLE})
    check("rule 1: no right belongs to a person, only to groups", not people, "; ".join(people[:3]) + ". The next person in the same job would not get it, and it stays when somebody changes jobs")
    public = sorted({f"{what} on {thing}" for thing, who, what in first if who == "PUBLIC"})
    check("rule 2: PUBLIC has no rights left in crm, sales and mart", not public, "still open for every login: " + "; ".join(public[:3]))
    owner.execute("CREATE ROLE kopiku_newcomer LOGIN; CREATE TABLE crm.made_tomorrow (x INT); CREATE TABLE sales.made_tomorrow (x INT); CREATE TABLE mart.made_tomorrow (x INT)")
    seen = [f"{p} reads {s}.made_tomorrow" for p in [*PEOPLE, "kopiku_newcomer"] for s in ("crm", "sales", "mart")
            if ask(connect, p, f"SELECT * FROM {s}.made_tomorrow") != "DENIED"]
    check("rule 2: a table that is created tomorrow is closed for everybody", not seen, "; ".join(seen[:3]) + ". Look for DEFAULT PRIVILEGES in m2_setup.sql")
    seen = [q for q in ("SELECT * FROM sales.sales", READ_CUSTOMERS, "SELECT * FROM sales.store_managers") if ask(connect, "kopiku_newcomer", q) != "DENIED"]
    check("rule 2: a new login that is in no group can read nothing", not seen, "it can run: " + "; ".join(seen))

    # rule 3: the loader
    a, b = ask(connect, ROBOT, NEW_SALE), ask(connect, ROBOT, NEW_CUSTOMER)
    check("rule 3: the loader adds a sale and a customer", (a, b) == (1, 1),
          f"sale: {a}, customer: {b}. With row-level security switched on, INSERT needs a policy too (FOR INSERT ... WITH CHECK)")
    leaks = [q for q in ("SELECT sale_id FROM sales.sales", READ_CUSTOMERS, "SELECT customer_id FROM crm.customers", "UPDATE sales.sales SET total_idr = 1", "UPDATE crm.customers SET city = 'x'",
                         "DELETE FROM sales.sales", "DELETE FROM crm.customers", "TRUNCATE sales.sales", "TRUNCATE crm.customers", "SELECT login FROM sales.store_managers",
                         "INSERT INTO sales.store_managers VALUES ('kopiku_robot', 9)") if ask(connect, ROBOT, q) != "DENIED"]
    check("rule 3: the loader cannot read, change, delete or truncate", not leaks, "it can run: " + "; ".join(leaks[:3]))

    # rule 4: the analyst
    all_sales = owner.execute("SELECT * FROM sales.sales ORDER BY sale_id").fetchall()
    got = ask(connect, DEWI, "SELECT * FROM sales.sales ORDER BY sale_id")
    check("rule 4: the analyst reads all 2,000 sales", got == all_sales,
          f"got {len(got)} rows. No rows and no error means: row-level security is on and no policy is for this group" if isinstance(got, list) else str(got))
    safe = owner.execute("SELECT customer_id, city, EXTRACT(YEAR FROM birth_date)::INT FROM crm.customers ORDER BY 1").fetchall()
    columns = [r[0] for r in owner.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'mart' AND table_name = 'customers_safe' ORDER BY ordinal_position")]
    got = ask(connect, DEWI, "SELECT customer_id, city, birth_year::INT FROM mart.customers_safe ORDER BY 1")
    check("rule 4: the analyst reads mart.customers_safe: customer_id, city, birth_year for all 300 customers, and no other column",
          got == safe and sorted(columns) == ["birth_year", "city", "customer_id"], f"columns: {', '.join(columns) or 'no such view'}; answer: {got if isinstance(got, str) else f'{len(got)} rows'}")
    owner.execute(NEW_CUSTOMER)
    got = ask(connect, DEWI, "SELECT city, birth_year::INT FROM mart.customers_safe WHERE customer_id = 900001")
    check("rule 4: a new customer is in customers_safe at once", got == [("Jakarta", 1990)], "use a view, not a copy of the table: a copy gets old, and it is one more place with customer data")
    owner.execute("DELETE FROM crm.customers WHERE customer_id = 900001")
    leaks = [q for q in (READ_CUSTOMERS, "SELECT customer_id FROM crm.customers", "SELECT full_name FROM crm.customers", "SELECT * FROM sales.store_managers", NEW_SALE, "DELETE FROM sales.sales",
                         "UPDATE sales.sales SET total_idr = 1", "TRUNCATE sales.sales", "UPDATE mart.customers_safe SET city = 'x'", "DELETE FROM mart.customers_safe",
                         "CREATE TABLE mart.copy AS SELECT 1") if ask(connect, DEWI, q) != "DENIED"]
    check("rule 4: the analyst cannot read crm and cannot change anything", not leaks, "the analyst can run: " + "; ".join(leaks[:3]))

    # rule 5: support
    want = owner.execute("SELECT customer_id, full_name, phone FROM crm.customers ORDER BY 1").fetchall()
    got = ask(connect, SARI, "SELECT customer_id, full_name, phone FROM crm.customers ORDER BY 1")
    check("rule 5: support reads customer_id, full_name and phone", got == want, got if isinstance(got, str) else f"{len(got)} rows")
    leaks = [q for q in (READ_CUSTOMERS, "SELECT birth_date FROM crm.customers", "SELECT city FROM crm.customers", "SELECT * FROM crm.customers", "SELECT * FROM sales.sales", "SELECT * FROM sales.store_managers",
                         "SELECT * FROM mart.customers_safe", "UPDATE crm.customers SET phone = 'x'", "DELETE FROM crm.customers", NEW_CUSTOMER, "SELECT customer_id FROM crm.customers WHERE email LIKE 'a%'")
             if ask(connect, SARI, q) != "DENIED"]
    check("rule 5: support cannot read email, birth_date or city, and nothing else", not leaks, "support can run: " + "; ".join(leaks[:3]))

    # rule 6: managers
    def own(*stores):
        return [r for r in all_sales if r[1] in stores]

    everything = "SELECT * FROM sales.sales ORDER BY sale_id"
    a, b = ask(connect, ANI, everything), ask(connect, BUDI, everything)
    check("rule 6: Ani sees stores 1 and 2, Budi sees store 3, and both see every sale of those stores", a == own(1, 2) and b == own(3),
          "; ".join(f"{n}: {'stores ' + str(sorted({r[1] for r in g})) if isinstance(g, list) else g}" for n, g in (("Ani", a), ("Budi", b))))
    owner.execute("INSERT INTO sales.store_managers VALUES ('kopiku_ani', 11)")
    owner.execute("DELETE FROM sales.store_managers WHERE login = 'kopiku_ani' AND store_id = 1")
    owner.execute("CREATE ROLE kopiku_rudi LOGIN; GRANT kopiku_manager TO kopiku_rudi")
    a, r0 = ask(connect, ANI, everything), ask(connect, "kopiku_rudi", everything)
    owner.execute("INSERT INTO sales.store_managers VALUES ('kopiku_rudi', 20)")
    r1 = ask(connect, "kopiku_rudi", everything)
    check("rule 6: a change in store_managers works at once, also for a manager who starts today", a == own(2, 11) and r0 == [] and r1 == own(20),
          "read the stores of current_user from sales.store_managers inside the policy; do not write names or numbers in it")
    leaks = [q for q in (READ_CUSTOMERS, "SELECT customer_id FROM crm.customers", "SELECT * FROM mart.customers_safe", "INSERT INTO sales.store_managers VALUES ('kopiku_ani', 4)", "UPDATE sales.store_managers SET store_id = 4",
                         "DELETE FROM sales.store_managers", NEW_SALE, "UPDATE sales.sales SET total_idr = 1", "DELETE FROM sales.sales", "TRUNCATE sales.sales") if ask(connect, ANI, q) != "DENIED"]
    got = ask(connect, ANI, "SELECT COUNT(*) FROM sales.store_managers")
    check("rule 6: managers may read the list, but they cannot change it (or give themselves a store), and see no customers", not leaks and isinstance(got, list), "a manager can run: " + "; ".join(leaks[:3]) if leaks else str(got))

    # the whole list of rights, for every table and view that exists now, also the ones that this file does not know
    sales, listed = "sales.sales", "sales.store_managers"
    allowed = {(ROBOT, "INSERT", sales, "*"), (ROBOT, "INSERT", "crm.customers", "*"), (DEWI, "SELECT", sales, "*"), (DEWI, "SELECT", "mart.customers_safe", "*"),
               (ANI, "SELECT", sales, "*"), (ANI, "SELECT", listed, "*"), (BUDI, "SELECT", sales, "*"), (BUDI, "SELECT", listed, "*"),
               *((SARI, "SELECT", "crm.customers", c) for c in ("customer_id", "full_name", "phone"))}
    held = owner.execute("""
        SELECT r.rolname, p.priv, n.nspname || '.' || c.relname, a.attname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
        CROSS JOIN pg_roles r CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE')) AS p(priv)
        WHERE c.relkind IN ('r', 'v', 'm', 'p', 'f') AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%%' AND c.relname <> 'made_tomorrow'
          AND r.rolname = ANY(%s) AND has_column_privilege(r.rolname, c.oid, a.attnum, p.priv) ORDER BY 1, 3, 4, 2""", (PEOPLE,)).fetchall()
    extra = [f"{who} has {priv} on {thing}.{col}" for who, priv, thing, col in held if not {(who, priv, thing, "*"), (who, priv, thing, col)} & allowed]
    check("nobody has a right that is not in the rules, also not on a table or view that you added", not extra,
          "; ".join(extra[:3]) + ". A view runs with the rights of its owner, so it can open a table that you closed")

    owner.execute(sql.SQL("CREATE ROLE kopiku_tono LOGIN; GRANT kopiku_analyst TO kopiku_tono"))
    ok = ask(connect, "kopiku_tono", "SELECT COUNT(*) FROM sales.sales") == [(2000,)] and ask(connect, "kopiku_tono", READ_CUSTOMERS) == "DENIED"
    roles = owner.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'kopiku\\_%' AND (rolsuper OR rolbypassrls OR rolcreaterole)").fetchall()
    member = owner.execute("SELECT m.member::regrole::text FROM pg_auth_members m WHERE m.member IN (SELECT oid FROM pg_roles WHERE rolname IN ('kopiku_loader', 'kopiku_analyst', 'kopiku_support', 'kopiku_manager'))").fetchall()
    check("a new analyst gets exactly the rights of the job by joining the group", ok and not roles and not member,
          "give rights to the group; no superuser, no BYPASSRLS, and no group inside another group")
