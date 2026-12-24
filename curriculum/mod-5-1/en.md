---
title: Big Company Missions: KopiKu Grows to 500 Stores
duration: one or two evenings per mission
summary: Optional missions for after the capstones. KopiKu now has 500 stores and several data teams, and new kinds of problems appear: a test that must never touch real reports, and more missions to come. You get the rules and a checker; you write the solution on your own computer, for free.
why: Small projects teach you to make a pipeline work. In a large company most pipelines already work. The hard part is changing them without breaking the work of other people. Interviewers ask about exactly this, and few beginner courses let you practise it.
---

## @outcomes
- Run one pipeline in two environments, dev and production, with all differences in a config file
- Block a production run until exactly the same code and config have passed in dev
- Explain to an interviewer how a change travels from your laptop to production, and what stops a bad one

## @prereq
Finish at least one capstone first (4.1 is the best match). You need Module 0.1 (virtual environment), 1.2 (idempotency, command-line options), 2.1 (DuckDB) and 2.5 (quality gates). Everything runs on your own computer. No cloud account is needed and nothing costs money.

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

## @lab Lab: the missions
Each mission has its own folder in your workspace `~/bigco` and its own part of the checker. Do them in any speed you like.

### @steps
1. **Setup.** Run the five commands from the first lesson. The checker must run and fail on the starter.
2. **Mission 1, the config.** Open `~/bigco/m1/config.json` and give dev the stores 1 to 50. Then write rules 1 and 2 in `~/bigco/m1/pipeline.py`.
3. **Mission 1, the reasons to stop.** Write rule 6 (no ticket, exit code 4) and rule 4 (too many rejected rows, exit code 3). Nothing may be written before these checks.
4. **Mission 1, the work.** Write rule 3 (delete the days of the file and insert them again, in one transaction) and rule 5 (the ticket).
5. **Try it like a user.** Run dev, then prod, on `labs/mod-5-1/data/sales_2026-03-01.csv` with `--home ~/bigco/m1/home`. Change one letter in a comment of `pipeline.py` and run prod again: it must refuse.
6. **Proof.** When `--mission all` passes, run `python3 scripts/prove.py mod-5-1 ~/bigco`.

### @files
- labs/mod-5-1/starter/m1/pipeline.py :: Mission 1: your working file, with the six rules at the top :: starter
- labs/mod-5-1/starter/m1/config.json :: Mission 1: the settings of dev and prod :: starter
- labs/mod-5-1/check.py :: The checker: one part per mission, three hint levels :: test
- labs/mod-5-1/check_m1.py :: The checks of mission 1 :: test
- labs/mod-5-1/fetch_data.py :: Makes three days of sales for 500 stores and verifies their hash :: config
- labs/mod-5-1/requirements.txt :: DuckDB :: config

### @deliverables
- `python3 labs/mod-5-1/check.py ~/bigco --mission all` passes on your own computer
- You can explain why dev and prod run the same code, and where their differences live
- You can explain what the fingerprint covers, and why a changed config must close the gate too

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

## @resources
- [The Twelve-Factor App: Config](https://12factor.net/config)
- [GitHub Docs: Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [DuckDB documentation: Transactions](https://duckdb.org/docs/stable/sql/statements/transactions)
- [Python documentation: hashlib](https://docs.python.org/3/library/hashlib.html)
