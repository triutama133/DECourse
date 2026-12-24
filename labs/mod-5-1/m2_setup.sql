-- Mission 2: KopiKu's database as it is TODAY, before you fix the rights. The checker runs this file first, then your grants.sql.
-- Everything in it is invented. Read it slowly: some of the rights at the bottom should make you nervous.

CREATE SCHEMA crm;      -- customers, with personal data
CREATE SCHEMA sales;    -- sales of all stores
CREATE SCHEMA mart;     -- things made for analysis; still empty

CREATE TABLE crm.customers (
    customer_id INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL,
    phone       TEXT NOT NULL,
    email       TEXT NOT NULL,
    birth_date  DATE NOT NULL,
    city        TEXT NOT NULL
);
INSERT INTO crm.customers
SELECT i, 'Customer ' || i, '+62800' || lpad((i * 7919 % 1000000)::text, 6, '0'), 'customer' || i || '@example.com',
       DATE '1960-01-01' + (i * 137 % 16000), (ARRAY['Jakarta', 'Bandung', 'Surabaya', 'Medan'])[i % 4 + 1]
FROM generate_series(1, 300) AS i;

CREATE TABLE sales.sales (
    sale_id     INTEGER PRIMARY KEY,
    store_id    INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    sold_at     TIMESTAMP NOT NULL,
    total_idr   BIGINT NOT NULL
);
INSERT INTO sales.sales
SELECT i, i % 20 + 1, i * 31 % 300 + 1, TIMESTAMP '2026-03-01 07:00' + i * INTERVAL '1 minute', (i * 17 % 200 + 18) * 1000
FROM generate_series(1, 2000) AS i;

-- which manager looks after which store
CREATE TABLE sales.store_managers (login TEXT NOT NULL, store_id INTEGER NOT NULL, PRIMARY KEY (login, store_id));
INSERT INTO sales.store_managers VALUES ('kopiku_ani', 1), ('kopiku_ani', 2), ('kopiku_budi', 3);

-- Four GROUPS (one per job) and five PEOPLE or programs that log in. In PostgreSQL both are called a role.
DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['kopiku_loader', 'kopiku_analyst', 'kopiku_support', 'kopiku_manager'] LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = r) THEN EXECUTE format('CREATE ROLE %I NOLOGIN', r); END IF;
    END LOOP;
    FOREACH r IN ARRAY ARRAY['kopiku_robot', 'kopiku_dewi', 'kopiku_sari', 'kopiku_ani', 'kopiku_budi'] LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = r) THEN EXECUTE format('CREATE ROLE %I LOGIN', r); END IF;
    END LOOP;
END $$;
GRANT kopiku_loader  TO kopiku_robot;              -- the nightly pipeline
GRANT kopiku_analyst TO kopiku_dewi;
GRANT kopiku_support TO kopiku_sari;
GRANT kopiku_manager TO kopiku_ani, kopiku_budi;

-- The rights of today. KopiKu had one shop and three people when somebody wrote this. PUBLIC means: every login, also the ones made tomorrow.
GRANT USAGE ON SCHEMA crm, sales, mart TO PUBLIC;
GRANT ALL ON ALL TABLES IN SCHEMA crm, sales TO PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA crm, sales, mart GRANT SELECT ON TABLES TO PUBLIC;   -- every NEW table is open too
-- "just for one afternoon", two years ago
GRANT USAGE ON SCHEMA crm TO kopiku_dewi;
GRANT SELECT ON crm.customers TO kopiku_dewi;
