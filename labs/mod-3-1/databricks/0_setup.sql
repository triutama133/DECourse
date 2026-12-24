-- Step 2: a schema (a folder for tables) and a volume (a folder for files).
CREATE SCHEMA IF NOT EXISTS workspace.kopiku;
CREATE VOLUME IF NOT EXISTS workspace.kopiku.landing;
