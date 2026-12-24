-- Mission 2: who may see what. The checker builds the database of m2_setup.sql and runs this file on it, as the owner of the database.
--
-- The rules (the checker tests each one, logged in as each person):
--   1. The file can run twice: the second run works and changes nothing. Rights go to the four groups, never to a person or to PUBLIC.
--   2. Everything that is open today is closed first: the rights of PUBLIC, the leftover right of one person, and the rule that opens every
--      new table. A table that somebody creates tomorrow in crm, sales or mart must be closed for everybody until it gets its own GRANT.
--   3. kopiku_loader (the nightly pipeline) may add rows to crm.customers and sales.sales. It cannot read, change or delete.
--   4. kopiku_analyst reads all rows of sales.sales, and the view mart.customers_safe(customer_id, city, birth_year) that you make here.
--      No access to anything in crm.
--   5. kopiku_support reads three columns of crm.customers: customer_id, full_name, phone. Nothing else.
--   6. kopiku_manager reads only the rows of sales.sales that belong to the stores of the person who is logged in. The list is in
--      sales.store_managers: managers may read that list, not change it. A new line in the list works at once, without running this file again.
--
-- Plain SQL only (no psql commands such as \d). Try things out with:
--   python3 labs/mod-5-1/ask_as.py ~/bigco kopiku_ani "SELECT store_id, COUNT(*) FROM sales.sales GROUP BY store_id"

-- TODO rule 2: close everything first

-- TODO rule 3: the loader

-- TODO rule 4: the safe view and the analyst

-- TODO rule 5: support

-- TODO rule 6: managers see their own stores (row-level security)
