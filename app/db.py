from contextlib import contextmanager
import os
import psycopg2
from psycopg2.extras import RealDictCursor


@contextmanager
def transaction(dsn=None):
    """One independent connection and transaction per operation; always close it."""
    target = dsn or os.environ.get("DATABASE_URL")
    if not target:
        raise psycopg2.OperationalError("DATABASE_URL is not configured")
    conn = psycopg2.connect(target, connect_timeout=5)
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SET LOCAL TIME ZONE 'UTC'")
                cur.execute("SET LOCAL lock_timeout = '5s'")
                yield cur
    finally:
        conn.close()
