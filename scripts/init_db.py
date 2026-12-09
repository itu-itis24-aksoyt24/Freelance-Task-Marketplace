"""Initialize an empty QueryCrew database atomically. No old database is migrated."""

import os
from pathlib import Path
import psycopg2


def initialize():
    root = Path(__file__).resolve().parents[1]
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' LIMIT 1")
                if cur.fetchone():
                    raise SystemExit("Refusing a nonempty public schema. Create a new M3 database.")
                for name in ["001_schema.sql", "002_history_and_guards.sql"]:
                    # Controlled SQL files are independently runnable in pgAdmin.
                    # Their outer wrappers are replaced here by one transaction.
                    source = (root / "sql" / name).read_text(encoding="utf-8")
                    source = source.replace("BEGIN;", "", 1).rsplit("COMMIT;", 1)[0]
                    cur.execute(source)
        print("Applied 001_schema.sql and 002_history_and_guards.sql atomically.")
    finally:
        conn.close()


if __name__ == "__main__":
    initialize()
