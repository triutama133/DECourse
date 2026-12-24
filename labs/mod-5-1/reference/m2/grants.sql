-- Mission 2, reference solution: close everything, then open exactly what each job needs.

-- rule 2: close. REVOKE of a right that is not there does nothing, so this can run again and again.
REVOKE ALL ON ALL TABLES IN SCHEMA crm, sales, mart FROM PUBLIC, kopiku_loader, kopiku_analyst, kopiku_support, kopiku_manager, kopiku_dewi;
REVOKE ALL ON SCHEMA crm, sales, mart FROM PUBLIC, kopiku_loader, kopiku_analyst, kopiku_support, kopiku_manager, kopiku_dewi;
ALTER DEFAULT PRIVILEGES IN SCHEMA crm, sales, mart REVOKE ALL ON TABLES FROM PUBLIC;

-- rule 3: the loader adds rows and nothing more
GRANT USAGE ON SCHEMA crm, sales TO kopiku_loader;
GRANT INSERT ON crm.customers, sales.sales TO kopiku_loader;

-- rule 4: the view runs with the rights of its owner, so the analyst needs no right on crm
CREATE OR REPLACE VIEW mart.customers_safe AS
SELECT customer_id, city, EXTRACT(YEAR FROM birth_date)::INTEGER AS birth_year
FROM crm.customers;
GRANT USAGE ON SCHEMA sales, mart TO kopiku_analyst;
GRANT SELECT ON sales.sales, mart.customers_safe TO kopiku_analyst;

-- rule 5: a right on three columns
GRANT USAGE ON SCHEMA crm TO kopiku_support;
GRANT SELECT (customer_id, full_name, phone) ON crm.customers TO kopiku_support;

-- rule 6: from here on a role sees a row of sales.sales only if a policy allows it
GRANT USAGE ON SCHEMA sales TO kopiku_manager;
GRANT SELECT ON sales.sales, sales.store_managers TO kopiku_manager;
ALTER TABLE sales.sales ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS manager_own_stores ON sales.sales;
CREATE POLICY manager_own_stores ON sales.sales FOR SELECT TO kopiku_manager
    USING (store_id IN (SELECT m.store_id FROM sales.store_managers AS m WHERE m.login = current_user));
DROP POLICY IF EXISTS analyst_all_rows ON sales.sales;
CREATE POLICY analyst_all_rows ON sales.sales FOR SELECT TO kopiku_analyst USING (true);
DROP POLICY IF EXISTS loader_adds_rows ON sales.sales;
CREATE POLICY loader_adds_rows ON sales.sales FOR INSERT TO kopiku_loader WITH CHECK (true);
