"""Coherent, fictional meeting dataset. Requires empty tables; commits atomically."""

from contextlib import nullcontext
import os
import secrets
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from werkzeug.security import generate_password_hash
from app.db import transaction
from app.services.history import append_event

TABLES = (
    "users", "categories", "tasks", "proposals", "assignments", "assignment_events", "profile_entries", "reviews", "reports",
    "moderation_actions",
)


def seed(dsn=None, cursor=None):
    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(18)
    now = datetime.now(timezone.utc)
    past = now - timedelta(days=20)
    with nullcontext(cursor) if cursor is not None else transaction(dsn) as cur:
        # Fixed identifiers only. No arbitrary user-provided table names.
        for table in TABLES:
            cur.execute("SELECT count(*) AS n FROM " + table)
            if cur.fetchone()["n"]:
                raise ValueError("Seed requires all ten tables to be empty. Nothing was changed.")

        def insert(query, args):
            cur.execute(query + " RETURNING *", args)
            return next(iter(cur.fetchone().values()))

        people = [
            ("client", "Deniz Yilmaz", False), ("freelancer", "Ece Demir", False), ("other", "Mert Kaya", False),
            ("newcomer", "Selin Aydin", False), ("secondclient", "Arda Can", False), ("admin", "Demo Moderator", True),
        ]
        u = {
            key: insert(
                "INSERT INTO users(email,password_hash,display_name,is_admin,created_at) VALUES(%s,%s,%s,%s,%s)",
                (key + "@example.com", generate_password_hash(password), name, admin, past - timedelta(days=30)),
            )
            for key, name, admin in people
        }
