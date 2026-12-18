"""Verify the running Flask database role without changing application data."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction

with transaction() as cur:
    cur.execute("""SELECT current_user AS name, rolsuper, rolcreaterole,
                          has_schema_privilege('public','CREATE') AS can_create
                   FROM pg_roles WHERE rolname=current_user""")
    role = cur.fetchone()
    if role["name"] != "querycrew_app" or role["rolsuper"] or role["rolcreaterole"] or role["can_create"]:
        raise SystemExit("Use the separate querycrew_app login without administration or schema creation rights.")

    cur.execute("""SELECT table_name, has_table_privilege(table_name,'DELETE') AS can_delete,
                          has_table_privilege(table_name,'TRUNCATE') AS can_truncate,
                          has_any_column_privilege(table_name,'UPDATE') AS can_update,
                          has_any_column_privilege(table_name,'INSERT') AS can_insert,
                          has_table_privilege(table_name,'SELECT') AS can_read
                   FROM information_schema.tables
                   WHERE table_schema='public' AND table_type='BASE TABLE'""")
    rows = cur.fetchall()
    if len(rows) != 10:
        raise SystemExit("Expected ten accessible marketplace tables.")
    for row in rows:
        name = row["table_name"]
        deletable = name in ("tasks", "categories", "profile_entries")
        editable = name not in ("reviews", "assignment_events", "moderation_actions")
        if (row["can_delete"] != deletable or row["can_update"] != editable or row["can_truncate"]
                or not row["can_insert"] or not row["can_read"]):
            raise SystemExit(f"Unexpected privileges for {name}. Check sql/005_runtime_permissions.sql.")
    cur.execute("""SELECT has_column_privilege('users','is_admin','UPDATE')
                       OR has_column_privilege('users','is_admin','INSERT') AS can_grant_admin""")
    if cur.fetchone()["can_grant_admin"]:
        raise SystemExit("Public registration or profile editing could set administrator status.")
print("PASS: querycrew_app has the expected table permissions and cannot grant admin status.")
