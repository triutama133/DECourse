---
title: Big Company Missions: KopiKu Grows to 500 Stores
duration: one or two evenings per mission
summary: Optional missions for after the capstones. KopiKu now has 500 stores and several data teams, and new kinds of problems appear: a test that must never touch real reports, customer data that too many people can see, a table that five teams use and you must change, and more missions to come. You get the rules and a checker; you write the solution on your own computer, for free.
why: Small projects teach you to make a pipeline work. In a large company most pipelines already work. The hard part is changing them without breaking the work of other people. Interviewers ask about exactly this, and few beginner courses let you practise it.
---

## @outcomes
- Run one pipeline in two environments, dev and production, with all differences in a config file
- Block a production run until exactly the same code and config have passed in dev
- Give each job in the company exactly the access it needs in PostgreSQL, and prove what each person cannot see
- Replace a column that five teams use, step by step, so that nobody's work breaks
- Explain to an interviewer how a change travels from your laptop to production, and what stops a bad one

## @prereq
Finish at least one capstone first (4.1 is the best match). You need Module 0.1 (virtual environment), 1.2 (idempotency, command-line options), 2.1 (DuckDB) and 2.5 (quality gates). Mission 2 also uses 1.3 (PostgreSQL). Everything runs on your own computer. No cloud account is needed and nothing costs money.

## @lesson How the missions work {optional}
> **In short:** each mission is one problem from a large company. You get rules, a starter file and a checker. You write the solution yourself.

KopiKu started with one shop. Now it has **500 stores**. There is a data team, a finance team and a marketing team, and they all read the same tables. When something breaks, it is no longer only your problem.

The missions are **optional**. The main course is complete without them. They stand on their own, so you can stop after any of them.

Set up once, from the course folder:

```bash
cd ~/projects/DECourse && source venv/bin/activate
pip install -r labs/mod-5-1/requirements.txt
python3 labs/mod-5-1/fetch_data.py          # makes three days of sales for 500 stores
mkdir -p ~/bigco && cp -r labs/mod-5-1/starter/m1 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 1
```

The last command runs the checker on the untouched starter. It must fail: you have not written anything yet. You should see three `FAIL` lines and `Summary: 1 passed, 3 failed`.

The checker copies your files to a private folder, runs them there, and compares the result with numbers it counts by itself. It never changes your files. If you are stuck for more than 30 minutes, ask for a hint with `--hint 1`, then 2, then 3.

:::ask The checker prints FAIL on the untouched starter. What does that mean?
@options
your computer is missing something, so reinstall Python
* nothing is wrong: you have not written the solution yet
the checker is broken and you should skip the mission
@why
A red result before you start is normal, and useful: it proves that the checker can fail. If it were green now, a green result later would mean nothing.
:::

## @lesson Mission 1: a safe place to make mistakes {optional}
> **In short:** you run the same pipeline in two places. **Dev** is small and safe. **Production** (prod) has the real reports. A change may enter prod only after it has passed in dev.

### The story
On Monday a colleague tests a small change in the sales pipeline. There is only one database, so the test writes into the real one. At nine o'clock the finance team opens its report: half of the revenue is missing. The colleague did nothing strange. The company simply had **no safe place to make mistakes**.

### Three ideas
**1. One code, two environments.** An **environment** is a complete place to run in: its own database, its own settings. You do not write a "dev version" and a "prod version" of the code. Then you would test one program and run another. You write **one** program and tell it where to run:

```bash
python pipeline.py --env dev  --input sales_2026-03-01.csv --home HOME
python pipeline.py --env prod --input sales_2026-03-01.csv --home HOME
```

**2. The differences live in a config file.** The code contains no database path. It reads `config.json` and takes the part for its environment:

```json
{
  "dev":  {"database": "dev/sales.duckdb",  "max_store_id": 50,   "max_reject_rate": 0.02},
  "prod": {"database": "prod/sales.duckdb", "max_store_id": null, "max_reject_rate": 0.02}
}
```

Dev works on 50 stores and not on 500, so a test is fast and cheap. `null` means "no limit".

**3. A ticket opens the door to prod.** After a good dev run, the pipeline writes a **release ticket**. The ticket has the **fingerprint** of the code and config that passed: a SHA-256, which you know from the hashes in Module 1.4. If you change one letter in either file, the fingerprint changes, the old ticket no longer fits, and prod stays closed until dev has passed again.

:::ask Why is there no default for --env, for example dev when nothing is given?
@options
because argparse cannot give a default to an option
* because you should always say which place you mean
because a default makes the pipeline much slower
@why
With a default, a forgotten option silently chooses for you. If the default is prod, a test hits the real reports. If it is dev, the nightly job writes to the wrong place and nobody notices. An error is better than a guess.
:::

:::drill python Choose the settings
Write `settings_for(config, env)`. It returns the settings of `env` from the dictionary `config`. If `env` is not in `config` (also when it is `None`), it raises a `ValueError`: never guess.
@starter
# write your function below this line

@check
defines("settings_for") ## Define settings_for(config, env).
settings_for({"dev": {"db": "a"}, "prod": {"db": "b"}}, "prod") == {"db": "b"} ## The settings of prod.
settings_for({"dev": {"db": "a"}, "prod": {"db": "b"}}, "dev") == {"db": "a"} ## The settings of dev.
raises_error(ValueError, settings_for, {"dev": {}}, "production") == True ## An unknown name is an error.
raises_error(ValueError, settings_for, {"dev": {}}, None) == True ## A missing name is an error too.
@hint
`if env not in config:` works for `None` too. Then `raise ValueError(...)`.
@solution
def settings_for(config, env):
    if env not in config:
        raise ValueError(f"unknown environment: {env}")
    return config[env]
:::

:::drill python May this run start?
Write `may_run(env, fingerprint, tickets)`. `tickets` is a list of the fingerprints that passed in dev. Dev may always run. Prod may run only if its fingerprint is in the list. Return `True` or `False`.
@starter
# write your function below this line

@check
defines("may_run") ## Define may_run(env, fingerprint, tickets).
may_run("dev", "aa11", []) == True ## Dev is always open.
may_run("prod", "aa11", []) == False ## Nothing has passed yet.
may_run("prod", "aa11", ["aa11"]) == True ## Exactly this code has passed.
may_run("prod", "bb22", ["aa11"]) == False ## The code was changed after the test.
@hint
Two cases with `or`: the environment is dev, or the fingerprint is in the list.
@solution
def may_run(env, fingerprint, tickets):
    return env == "dev" or fingerprint in tickets
:::

:::talk The change was only one line
@teacher Your new version passed in dev this morning, so its ticket is there. Just before you start prod, you see a spelling mistake in a log message and fix it. One word, in one line.
@ask You start the prod run. What should happen?
@choice It runs, because a log message cannot change the numbers | You are probably right about this change. But who decides which changes are too small to test? Many night incidents start with "it was only one line". Try again.
@choice * It is refused, because this exact code has never passed in dev | Yes. The fingerprint is different, so the ticket does not fit. You run dev again, it takes a few seconds, and prod opens.
@choice It runs, but it prints a warning about the changed file | At three in the morning nobody reads a warning. A rule that only warns is not a gate. Try again.
@teacher The gate does not judge your change. It asks one simple question: did exactly this pass? That is also why it is fair: it is the same for the newest colleague and for the most senior one.
:::

### The six rules
These rules are also at the top of the starter file. The checker tests each one.

1. `--env` is required: `dev` or `prod`. Missing or unknown: exit code `2`, and nothing is written.
2. Every difference between the two comes from `config.json`. No path and no store limit in the code.
3. The table is `daily_store_sales(store_id, sale_date, orders, revenue_idr)`. Running one day twice leaves the same rows.
4. A sale is rejected when `total_idr` is not a whole number above 0. More than `max_reject_rate` rejected: exit code `3`, and the database is not touched.
5. After a good dev run, write `HOME/releases/<fingerprint>.json`.
6. Prod without the ticket of its own fingerprint: exit code `4`, and prod is not touched.

Look at the order. Rules 1, 6 and 4 are reasons to **stop**. They all come before the first write. "Refuse first, write last" is a good habit for every pipeline.

> 💡 **Practice pause:** write rule 1 and rule 2 now, then run `python3 labs/mod-5-1/check.py ~/bigco --mission 1`. The first four lines should say `PASS`. Then go on with rule 6, 4, 3 and 5.

### How large companies do this
The idea is the same, with bigger tools. The code lives in Git. A pull request starts automatic tests (**CI**, Module 1.2). After a review, a tool builds the release and installs it in an environment called **staging**, a copy of prod, and then in prod. That is **CD**, continuous delivery. Your ticket plays the role of the green check mark, and your fingerprint plays the role of the Git commit ID.

One difference is important: in a real company, a person cannot write into prod with a personal login at all. Only the deployment tool can. In this mission a person could write a false ticket by hand. The gate protects against mistakes, not against somebody who wants to cheat.

**What you can now say in an interview:** "I ran one pipeline in dev and prod with all differences in config. A production run was refused unless a fingerprint of exactly that code and config had passed in dev, and I tested that a changed config closes the gate again."

## @lesson Mission 2: who may see what {optional}
> **In short:** today every login at KopiKu can read every phone number and delete every sale. You close everything first, and then open exactly what each job needs. This is called **least privilege**.

### The story
A student does an internship at the marketing team. On the second day the student opens the customer table, just to look around, and sees the names, phone numbers and birth dates of all customers. Nothing was hacked. Years ago, when KopiKu had one shop, somebody wrote "everybody may do everything", because it was easy. Nobody ever changed it.

Personal data is protected by law, in Indonesia (UU PDP) and in many other countries. "Nobody noticed" is not an excuse. So the data team gets this job.

### Set up
This mission uses a real PostgreSQL. The checker starts a small private one and throws it away afterwards.

```bash
pip install -r labs/mod-5-1/requirements.txt
cp -r labs/mod-5-1/starter/m2 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 2
```

You should see `Summary: 6 passed, 14 failed`. (On Python 3.14 there is no embedded PostgreSQL. Run `python3 scripts/doctor.py mod-5-1`: it shows the Docker commands.)

There is also a small helper. It runs one query **as one of KopiKu's people**, so you see what they see:

> 🛠 **Try it (5 min, in your own terminal).** Dewi is an analyst. Ask for customer data with her login, with the rights of today:
> `python3 labs/mod-5-1/ask_as.py ~/bigco kopiku_dewi "SELECT full_name, email FROM crm.customers LIMIT 2" --today`
> **You should see:** two names with their email addresses. When your mission is finished, run the same line without `--today`: the answer is `permission denied for schema crm`.

### Four ideas
**1. Give rights to a job, not to a person.** In PostgreSQL a login and a group are both called a **role**. KopiKu has four groups: `kopiku_loader`, `kopiku_analyst`, `kopiku_support` and `kopiku_manager`. People are members of a group. A new analyst joins the group and has the right access in one second. Someone who leaves the team leaves the group, and nothing is forgotten.

**2. Close first, then open.** `GRANT` opens and `REVOKE` closes. `PUBLIC` is a special name: it means every login, also the ones that somebody makes tomorrow. To read a table a role needs **two** rights: `USAGE` on the schema (the door of the building) and `SELECT` on the table (the door of the room).

```sql
REVOKE ALL ON ALL TABLES IN SCHEMA crm FROM PUBLIC;
GRANT USAGE ON SCHEMA crm TO kopiku_support;
```

There is one hidden door. `ALTER DEFAULT PRIVILEGES` decides who may use tables that **do not exist yet**. In KopiKu's database it opens every new table for everybody. If you close only the tables of today, the problem is back tomorrow.

**3. Show fewer columns.** An analyst wants to know how many customers live in Bandung, and how old they are. For this nobody needs a name or a phone number. There are two tools:
- A **view** with only the safe columns. A normal view runs with the rights of its **owner**, so the analyst can read the view without any right on the table behind it.
- A right on **some columns**: `GRANT SELECT (customer_id, full_name) ON crm.customers TO ...`. Then `SELECT *` fails, and only the named columns work.

**4. Show fewer rows.** The manager of store 3 may see the sales of store 3 only. You could make one view per store, but then you have 500 views. **Row-level security** does it with one rule, a **policy**. The database adds the policy to every query, whatever the user writes:

```sql
ALTER TABLE sales.sales ENABLE ROW LEVEL SECURITY;
CREATE POLICY manager_own_stores ON sales.sales FOR SELECT TO kopiku_manager
    USING (store_id IN (SELECT m.store_id FROM sales.store_managers AS m WHERE m.login = current_user));
```

`current_user` is the login that asks. Be careful with the first line: as soon as row-level security is on, a group **without** a policy sees zero rows, and there is no error message.

:::ask You switch on row-level security for sales.sales and write a policy for the managers only. What does the analyst see now?
@options
all rows, because the policy is only about managers
an error that says permission denied
* zero rows, and no error at all
@why
With row-level security on, everything is hidden unless a policy shows it. The analyst still has SELECT, so there is no error, just an empty answer. A dashboard would show 0 sales. That is why each group that uses the table needs its own policy.
:::

:::drill python The rows a manager may see
A policy is a filter that the database adds for you. Build the same filter in Python. `sales` is a list of dictionaries with `store_id`. `managers` is a list of pairs `(login, store_id)`. Write `visible_sales(sales, managers, login)`: it returns only the sales of the stores of this login.
@starter
# write your function below this line

@check
defines("visible_sales") ## Define visible_sales(sales, managers, login).
visible_sales([{"store_id": 1}, {"store_id": 3}], [("ani", 1), ("budi", 3)], "ani") == [{"store_id": 1}] ## Ani sees store 1.
visible_sales([{"store_id": 1}, {"store_id": 2}, {"store_id": 3}], [("ani", 1), ("ani", 2)], "ani") == [{"store_id": 1}, {"store_id": 2}] ## A manager can have two stores.
visible_sales([{"store_id": 1}], [("ani", 1)], "rudi") == [] ## Not in the list: no rows.
@hint
First collect the stores of this login in a set. Then keep the sales whose `store_id` is in the set.
@solution
def visible_sales(sales, managers, login):
    stores = {store for name, store in managers if name == login}
    return [s for s in sales if s["store_id"] in stores]
:::

:::drill python What an analyst may know about a customer
Write `safe_customer(customer)`. It gets a dictionary with `customer_id`, `full_name`, `phone`, `birth_date` (text such as `"1990-05-17"`) and `city`. It returns a **new** dictionary with only `customer_id`, `city` and `birth_year` (a whole number).
@starter
# write your function below this line

@check
defines("safe_customer") ## Define safe_customer(customer).
safe_customer({"customer_id": 7, "full_name": "Customer 7", "phone": "+62800", "birth_date": "1990-05-17", "city": "Medan"}) == {"customer_id": 7, "city": "Medan", "birth_year": 1990} ## Three fields, and the year is a number.
"email" not in safe_customer({"customer_id": 7, "full_name": "x", "phone": "x", "birth_date": "1990-05-17", "city": "Medan", "email": "x@example.com"}) ## A new column in the source must not leak through.
@hint
Name the fields that you want. Do not copy the dictionary and delete fields: a new field would then slip through. The year is `int(customer["birth_date"][:4])`.
@solution
def safe_customer(customer):
    return {"customer_id": customer["customer_id"], "city": customer["city"], "birth_year": int(customer["birth_date"][:4])}
:::

:::talk The hashed phone number
@teacher Marketing wants to recognise the same customer in two systems. A colleague says: "Put the MD5 hash of the phone number in the safe view. Nobody can turn a hash back into a number."
@ask What do you answer?
@choice Good idea: a hash cannot be reversed, so it is anonymous | It is true that you cannot calculate backwards. But think of somebody who has a computer and a list of all possible phone numbers. Try again.
@choice * No: someone can hash every possible phone number and compare | Right. There are not many possible phone numbers for a computer. It hashes all of them and looks up yours. A hash of a phone number is still personal data.
@choice Better use SHA-256, because MD5 is old and weak | SHA-256 is stronger in other ways, but the trick is the same: hash all possible numbers and compare. Try again.
@teacher If two systems must recognise one customer, use a number that means nothing outside KopiKu, such as `customer_id`. Or use a hash with a secret key, and keep that key away from the analysts.
:::

### The six rules
The full text is at the top of `~/bigco/m2/grants.sql`. In short:

1. The file can run twice. Rights go to groups, never to a person or to `PUBLIC`.
2. Close everything that is open today, also for new tables. One person has a leftover right: find it in `m2_setup.sql`.
3. The loader adds customers and sales. It cannot read, change or delete.
4. The analyst reads all sales, and the view `mart.customers_safe(customer_id, city, birth_year)`.
5. Support reads `customer_id`, `full_name` and `phone`, nothing else.
6. A manager reads only the sales of the stores listed for this login in `sales.store_managers`, and cannot change that list.

> 💡 **Practice pause:** open `labs/mod-5-1/m2_setup.sql` and read the last ten lines. For each `GRANT`, say aloud who gets what. Then write rule 2 and run the checker before you open anything.

### How large companies do this
Snowflake, BigQuery and Databricks have the same ideas with other names: masking policies for columns, row access policies for rows, and groups that come from the company's login system. The rights live in Git, as your `grants.sql` does, and a change needs a review. A few times a year somebody asks for the list "who can see what", and compares it with what each job needs.

**What you can now say in an interview:** "I replaced open access with least privilege in PostgreSQL: rights only for groups, a view without personal data, column rights for support, and row-level security so that each manager sees only their own stores. I tested it by logging in as each person, and I also tested what they must not see."

## @lesson Mission 3: change a table that five teams use {optional}
> **In short:** you never change a shared table in one jump. You **add** the new column, **fill** it, let every team **move**, and only then **remove** the old one. After each step everything still works.

### The story
The first programmer of KopiKu stored the total of an order as text: `Rp 25.000`. Every team that wants to calculate with it needs a long expression to turn the text into a number. You want a real number column, `total_idr`.

"Easy," says a colleague, "I rename the column tonight." But five teams read this table, and a program writes to it every minute. If you rename the column at 22:00, the program stops at 22:01, and at 9:00 five reports are broken. Nobody did anything wrong. They used what was there yesterday.

A table that others read is a **promise**. You can change it, but not suddenly.

### Set up
```bash
cp -r labs/mod-5-1/starter/m3 ~/bigco/
python3 labs/mod-5-1/check.py ~/bigco --mission 3
```

You should see `Summary: 1 passed, 1 failed`. This mission needs only DuckDB. A helper runs your files on a fresh practice database, so you can look at the result of each step:

> 🛠 **Try it (5 min, in your own terminal).** Look at the table before you change it:
> `python3 labs/mod-5-1/run_sql.py ~/bigco 1_expand.sql`
> **You should see:** the first 8 of 3,000 orders. The column `total` has texts in different forms, such as `Rp 496.000` and `822000`. After you have written step 1, run the same line again: there is a new column, full of `None`.

### Expand, move, contract
This way of working has a name: **expand and contract**. Some people call it a parallel change.

| Step | What you do | Who notices? | Can you go back? |
|---|---|---|---|
| 1. Expand | add `total_idr`, empty | nobody | yes, drop it |
| 2. Backfill | fill it for the old rows | nobody | yes, drop it |
| 3. Move | the program and the five teams change to `total_idr`, one by one | each team, on its own day | yes, team by team |
| 4. Contract | remove `total` | nobody, if step 3 is really finished | **no** |

While both columns exist, the new program writes **both**. That is a little extra work for a few weeks, and it buys you time: no team has to change on the same day as another team.

:::ask You add the new column as `total_idr BIGINT NOT NULL`. The program that adds orders does not know the new column yet. What happens?
@options
nothing, because the column is new and still empty
* the program stops with an error: it gives no value for a column that must have one
the database fills in 0 by itself for each new order
@why
`NOT NULL` is a rule for every program that writes, also for the ones that you have not changed yet. Add the column without the rule. When everybody writes it, you can add the rule later.
:::

### Backfill: fill the past
**Backfill** means: fill in old rows afterwards. Three rules make it safe:
- Fill only what is empty (`WHERE total_idr IS NULL`). A row that already has a number was written by the new program, and that program knows better.
- It can run again. The old program keeps adding rows without a number until it is replaced, so you will need a second run.
- A text without a number (`''`, `n/a`, `free`) stays `NULL`. Never write 0: zero is a price, `NULL` says "we do not know".

Careful with the text. In Indonesia a dot separates thousands and a comma starts the cents. If you simply remove everything that is not a digit, `Rp 25.000,00` becomes 2500000: one hundred times too much, and no error.

:::drill python From text to rupiah
Write `to_rupiah(text)`. It returns a whole number for the forms `Rp 25.000`, `Rp25.000`, `25000` and `Rp 25.000,00`. For a text without a number it returns `None`.
@starter
# write your function below this line

@check
defines("to_rupiah") ## Define to_rupiah(text).
to_rupiah("Rp 25.000") == 25000 ## The dot separates thousands.
to_rupiah("Rp1.250.000") == 1250000 ## No space, two dots.
to_rupiah("25000") == 25000 ## Only digits.
to_rupiah("Rp 25.000,00") == 25000 ## The part after the comma is cents, not thousands.
to_rupiah("n/a") is None ## No number: None, not 0.
to_rupiah("") is None ## An empty text too.
@hint
First take the part before the comma: `text.split(",")[0]`. Then remove `Rp`, the dots and the spaces. `digits.isdigit()` tells you if a number is left.
@solution
def to_rupiah(text):
    digits = text.split(",")[0].replace("Rp", "").replace(".", "").strip()
    return int(digits) if digits.isdigit() else None
:::

### Who still reads the old column?
This is the question that people forget. You sent a message, everybody said "yes, done", and still one report was forgotten. Do not ask people, ask the **query log**. Every large database keeps one: who ran which query, and when.

In this mission the log is the table `query_log(team, ran_at, query_text)`. You look for `total` in the text. There are three traps:
- `LIKE '%total%'` also finds `total_idr`, so you would wait for ever. You want the whole word: `regexp_matches(lower(query_text), '\btotal\b')`. The sign `\b` means "the edge of a word".
- `SELECT *` does not name the column, but reads it.
- A log line from last month is not a reason to wait. Look at the last 7 days only.

:::drill python Does this query still read the old column?
Write `reads_old(query)`. It returns `True` if the query uses the word `total` (large or small letters), or if it reads `SELECT *`. `total_idr` and `COUNT(*)` are fine. The line `import re` is already there.
@starter
import re

# write your function below this line

@check
defines("reads_old") ## Define reads_old(query).
reads_old("SELECT total FROM orders") == True ## The old column.
reads_old("SELECT MAX(Total) FROM orders") == True ## Capital letters make no difference in SQL.
reads_old("SELECT total_idr FROM orders") == False ## The new column.
reads_old("SELECT * FROM orders") == True ## All columns: also the old one.
reads_old("SELECT COUNT(*) FROM orders") == False ## This counts rows, it reads no column.
@hint
Work with `q = query.lower()`. Two searches with `or`: `re.search(r"\btotal\b", q)` and `re.search(r"select\s+\*", q)`. Put `bool(...)` around the result.
@solution
import re


def reads_old(query):
    q = query.lower()
    return bool(re.search(r"\btotal\b", q) or re.search(r"select\s+\*", q))
:::

:::talk Everybody says "done"
@teacher All five teams have answered your message: "we use the new column". It is Friday afternoon. Your file `4_contract.sql` has one line, and it is ready.
@ask What do you do first?
@choice Run it now, because all five teams have said yes | They mean it. But a report that runs once a month is easily forgotten, and this step cannot be undone. Try again.
@choice * Run 3_ready.sql, and remove the column only if it gives no rows | Yes. The query log knows what people forget. And if one team is still in the list, you have a name to phone.
@choice Send one more message, to be really sure | A second message gives the same answer as the first one. You need a fact, not a promise. Try again.
@teacher And if the list is empty on Friday afternoon? Then it is also empty on Monday morning, when everybody is there to help if something goes wrong. A step that you cannot undo can wait for a good moment.
:::

### The files
The exact rules are at the top of `~/bigco/m3/1_expand.sql`. You write:

1. `1_expand.sql`: add the column.
2. `2_backfill.sql`: fill it.
3. `3_ready.sql`: one row for every reason to wait. No rows means "go".
4. `new/finance.sql` and four more: the five queries of the teams with the new column. The old ones are in `labs/mod-5-1/m3_teams/`. The answers must be exactly the same.
5. `4_contract.sql`: remove the old column.

The checker plays the whole story: the old program adds orders between your steps, the new program starts, the teams move one by one.

> 💡 **Practice pause:** write steps 1 and 2 first and run the checker. Look at the finance query: it already has the expression that you need for the backfill.

### How large companies do this
The same steps, over weeks. Tools such as Flyway, Liquibase or dbt run the numbered files in order and remember which ones have run. The rule "add, never rename" is part of many **data contracts** (Module 2.5). In a table with billions of rows the backfill runs in small parts, so that it does not block the others.

**What you can now say in an interview:** "I replaced a text column that five teams used with a numeric one, without downtime: expand, dual write, backfill that can run again, five queries with proven equal results, and I removed the old column only when the query log showed that nobody had read it for a week."

## @lab Lab: the missions
Each mission has its own folder in your workspace `~/bigco` and its own part of the checker. Do them in any speed you like.

### @steps
1. **Setup.** Run the five commands from the first lesson. The checker must run and fail on the starter.
2. **Mission 1, the config.** Open `~/bigco/m1/config.json` and give dev the stores 1 to 50. Then write rules 1 and 2 in `~/bigco/m1/pipeline.py`.
3. **Mission 1, the reasons to stop.** Write rule 6 (no ticket, exit code 4) and rule 4 (too many rejected rows, exit code 3). Nothing may be written before these checks.
4. **Mission 1, the work.** Write rule 3 (delete the days of the file and insert them again, in one transaction) and rule 5 (the ticket).
5. **Try it like a user.** Run dev, then prod, on `labs/mod-5-1/data/sales_2026-03-01.csv` with `--home ~/bigco/m1/home`. Change one letter in a comment of `pipeline.py` and run prod again: it must refuse.
6. **Mission 2, close.** Copy `labs/mod-5-1/starter/m2` into `~/bigco`, read `labs/mod-5-1/m2_setup.sql`, and write rule 2 in `~/bigco/m2/grants.sql`. Run the checker with `--mission 2`.
7. **Mission 2, open.** Write rules 3, 4 and 5, one group at a time. After each one, look through the eyes of that person with `ask_as.py`.
8. **Mission 2, rows.** Write rule 6 last. When the analyst suddenly sees zero rows, you know which policy is missing.
9. **Mission 3, add.** Copy `labs/mod-5-1/starter/m3` into `~/bigco`. Write `1_expand.sql` and `2_backfill.sql`, and look at the result with `run_sql.py`.
10. **Mission 3, ready?** Write `3_ready.sql`: first the two reasons about the numbers, then the reason about the query log.
11. **Mission 3, move and remove.** Write the five queries in `new/`, and last `4_contract.sql`.
12. **Proof.** When `--mission all` passes, run `python3 scripts/prove.py mod-5-1 ~/bigco`.

### @files
- labs/mod-5-1/starter/m1/pipeline.py :: Mission 1: your working file, with the six rules at the top :: starter
- labs/mod-5-1/starter/m1/config.json :: Mission 1: the settings of dev and prod :: starter
- labs/mod-5-1/starter/m2/grants.sql :: Mission 2: your working file, with the six rules at the top :: starter
- labs/mod-5-1/m2_setup.sql :: Mission 2: the database and the rights of today :: data
- labs/mod-5-1/ask_as.py :: Mission 2: run a query as one of KopiKu's people :: config
- labs/mod-5-1/starter/m3/1_expand.sql :: Mission 3: step 1, with all rules at the top :: starter
- labs/mod-5-1/starter/m3/2_backfill.sql :: Mission 3: step 2 :: starter
- labs/mod-5-1/starter/m3/3_ready.sql :: Mission 3: step 3 :: starter
- labs/mod-5-1/starter/m3/4_contract.sql :: Mission 3: the last step :: starter
- labs/mod-5-1/starter/m3/new/finance.sql :: Mission 3: one of the five new queries :: starter
- labs/mod-5-1/m3_teams/finance.sql :: Mission 3: one of the five old queries :: data
- labs/mod-5-1/run_sql.py :: Mission 3: run your files on a fresh practice database :: config
- labs/mod-5-1/check.py :: The checker: one part per mission, three hint levels :: test
- labs/mod-5-1/check_m1.py :: The checks of mission 1 :: test
- labs/mod-5-1/check_m2.py :: The checks of mission 2 :: test
- labs/mod-5-1/check_m3.py :: The checks of mission 3 :: test
- labs/mod-5-1/m3_data.py :: Builds the table and the query log of mission 3 :: config
- labs/mod-5-1/m2_db.py :: Starts the private PostgreSQL for mission 2 :: config
- labs/mod-5-1/fetch_data.py :: Makes three days of sales for 500 stores and verifies their hash :: config
- labs/mod-5-1/requirements.txt :: DuckDB, and PostgreSQL for mission 2 :: config

### @deliverables
- `python3 labs/mod-5-1/check.py ~/bigco --mission all` passes on your own computer
- You can explain why dev and prod run the same code, and where their differences live
- You can explain what the fingerprint covers, and why a changed config must close the gate too
- You can say for each of the four groups what it can see, what it cannot see, and which line of `grants.sql` decides that
- You can explain in which order you change a shared table, and which step cannot be undone

### @verify
```bash
python3 labs/mod-5-1/check.py ~/bigco --mission all
python3 scripts/prove.py mod-5-1 ~/bigco
```

## @chaos The test that emptied the real table
### @scenario
A chain with hundreds of stores has one sales table. All reports read it. An engineer wants to try a faster way to load it. The script starts by deleting everything in the table, because "I will load it again in a minute". The connection settings on the laptop are the same as in production: there is only one database, and everybody uses the same login.

The delete works. The load stops halfway with an error. It is 8:55. At 9:00 the store managers open their reports and see almost nothing.

### @cause
There was **no separate place for tests**, and nothing asked "has this passed anywhere before?". The engineer made a normal mistake. The missing walls turned it into an incident.

Two more things made it worse: a personal login could delete a production table, and the delete and the load were not in one transaction, so half a job became visible.

### @fix
1. **Restore first**: bring the table back from time travel or a backup (Module 2.6), and check the totals against the source.
2. **Create a dev environment** with its own database and a small part of the data.
3. **Remove write access** to production from personal logins. Only the deployed pipeline may write there.
4. **Add a gate**: production accepts only a version that has passed in dev.
5. **Put delete and insert in one transaction**, so that readers see the old table or the new one, never half of it.

### @pattern
People will always make mistakes, so give the mistakes a harmless place to happen. Use one code base, keep the differences in config, and let production accept only what has already passed.

## @quiz
### Why should dev and prod run the same code?
- [ ] Two versions would need two databases, and that costs far too much money for most teams
- [x] If they differ, you test one program and then run another one that nobody has tested
- [ ] The same code makes both environments hold exactly the same rows at every moment
- [ ] Git cannot store two versions of one file, so there is no other way to do it

> A test only says something about the thing that was tested. Differences such as the database and the size of the data belong in config.

### Where should the path of the production database be written?
- [ ] In the code, inside an `if env == "prod"` block, so that everyone can read it there
- [ ] In the name of the script, so that nobody can start the wrong one by mistake
- [x] In the config of the prod environment, which the code reads when it starts up
- [ ] In a message to the team, because a path like this one is a secret for outsiders

> The code asks the config where to write. A new environment is then a new block of config, and no change in the code.

### A pipeline is started without `--env`. What is the safest behaviour?
- [ ] Use dev, because a run in dev can never do any harm to anyone in the company
- [ ] Use the environment of the previous run, since that is most likely what was meant
- [ ] Run in both environments, one after the other, and compare the two results at the end
- [x] Stop with an error and write nothing, because it does not know which place is meant

> A silent default hides the mistake. If the nightly job forgets the option and lands in dev, prod quietly gets no new data.

### What does the fingerprint in the release ticket prove?
- [x] That exactly this code and this config have passed in dev, down to the last letter
- [ ] That the code contains no mistakes, because a SHA-256 checks the logic of a program
- [ ] That the person who started the run has permission to change production tables
- [ ] That the data in dev and the data in prod are the same on the day of the release

> The hash only identifies the files. It says "this is the version that passed". How good the test was is a separate question.

### Someone changes only `config.json` after the dev run. Should prod still open?
- [ ] Yes, because the code is the same and only code can have bugs in a pipeline
- [x] No, a wrong setting can break prod as badly as wrong code, so it must be tested too
- [ ] Yes, but only if the person writes down the reason for the change in the ticket
- [ ] No, because config files must never be changed again after the first release

> A wrong database path or limit is one of the most common causes of incidents. That is why the fingerprint covers both files.

### Dev works on 50 of the 500 stores. What is a risk of this?
- [ ] The dev run takes longer than the prod run because it has to skip 450 stores
- [ ] The two environments can no longer use the same table names or the same columns
- [x] A problem that exists only in the other stores is not seen before the prod run
- [ ] None, because all stores send their data in the same way and at the same time

> A small dev is fast and cheap, but it does not see everything. That is why prod keeps its own quality gate (rule 4), and why large companies add a staging environment with full data.

### In which order should a careful pipeline work?
- [ ] Write the data, check it, and delete it again if the check finds a problem
- [ ] Open the database, delete the old day, check the file, then insert the new rows
- [x] Check every reason to stop first, and write only when none of them applies
- [ ] Write the release ticket, run the checks, and then load the data into the table

> Refuse first, write last. A refused run then leaves everything exactly as it was, and you never have to clean up.

### What does this gate NOT protect you from?
- [ ] A prod run with code that was changed after the last good dev run was finished
- [ ] A prod run with a config that was changed after the last good dev run was finished
- [ ] A first prod run of a new pipeline that nobody has ever started in dev before
- [x] A person with write access who creates a false ticket or edits prod directly

> The gate stops mistakes, not cheating. Real companies also take write access to production away from personal logins, which is the subject of access control.

### You switch on row-level security and one dashboard suddenly shows 0 sales. What is the likely cause?
- [ ] The policy deleted the old rows, so that the table has to be loaded again from the source
- [x] The group of the dashboard has no policy, so it gets an empty answer instead of an error
- [ ] Row-level security makes queries so slow that the dashboard stops waiting for an answer
- [ ] The dashboard has lost its right to use the schema, and it hides the error from its users

> With row-level security on, rows are hidden unless a policy shows them. A missing `SELECT` or `USAGE` gives an error. A missing policy gives silence.

### Why give rights to a group and not directly to a person?
- [ ] PostgreSQL does not allow a GRANT to a login, so there is no other way to do it anyway
- [ ] A group is faster, because the database has to check only one right for each query
- [x] When somebody joins or leaves a job, one membership changes and no old right is left behind
- [ ] The members of a group can see each other's queries, which makes a yearly review easier

> Rights given to a person "for one afternoon" are easy to forget. In this mission one of them was two years old.

### In which order do you replace a column that other teams read?
- [ ] Rename the column at night, and tell all the teams about the new name in the morning
- [ ] Remove the old column, add the new column, and then fill it again from the source files
- [x] Add the new column, fill it, let every team move, and remove the old column at the end
- [ ] Make a copy of the table for each of the teams, so that everyone has a private version

> In this order there is no moment at which something that worked yesterday stops working. Only the last step cannot be undone.

### All teams say that they have moved. Why look at the query log before you remove the old column?
- [ ] The log makes the removal faster, because the database then knows which rows to skip
- [x] A forgotten report still reads the column, and the log shows it while people do not know
- [ ] The database refuses to remove a column until somebody has read the whole query log
- [ ] The log holds a copy of the old column, so that you can restore it when it is needed

> People answer from memory. The log shows what really ran. A report that runs only once a week or once a month is the typical one that everybody forgets.

## @resources
- [The Twelve-Factor App: Config](https://12factor.net/config)
- [GitHub Docs: Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [Martin Fowler: Parallel Change (expand and contract)](https://martinfowler.com/bliki/ParallelChange.html)
- [PostgreSQL documentation: Privileges](https://www.postgresql.org/docs/16/ddl-priv.html)
- [PostgreSQL documentation: Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html)
- [DuckDB documentation: Transactions](https://duckdb.org/docs/stable/sql/statements/transactions)
- [Python documentation: hashlib](https://docs.python.org/3/library/hashlib.html)
