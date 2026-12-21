"""Show actual table counts and live PostgreSQL constraint definitions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from scripts.seed_demo import TABLES

with transaction() as cur:
    for name in TABLES:
        cur.execute("SELECT count(*) AS n FROM " + name)
        print(f"{name}: {cur.fetchone()['n']} rows")
    cur.execute("""SELECT t.relname AS table_name,c.conname,pg_get_constraintdef(c.oid) AS definition
                   FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
                   JOIN pg_namespace n ON n.oid=t.relnamespace
                   WHERE n.nspname=current_schema() ORDER BY t.relname,c.conname""")
    for row in cur.fetchall():
        print(row["table_name"], row["conname"], row["definition"], sep=" | ")
    cur.execute("SELECT indexname,indexdef FROM pg_indexes WHERE schemaname=current_schema() ORDER BY tablename,indexname")
    for row in cur.fetchall():
        print(row["indexname"], row["indexdef"], sep=" | ")