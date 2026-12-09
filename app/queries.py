"""Executable versions of the five M2 queries, kept in one SQL source file."""

import re
from pathlib import Path
from app.members.common import active
from app.services.acceptance import RuleViolation

SOURCE = Path(__file__).resolve().parents[1] / "sql" / "003_query_examples.sql"


def statements():
    # Repository-controlled SQL has no semicolons inside string literals.
    source = re.sub(r"--[^\n]*", "", SOURCE.read_text(encoding="utf-8"))
    return [s.strip() for s in source.split(";") if s.strip()]


def run_query(cur, number, actor_id, **values):
    if number not in range(1, 7):
        raise ValueError("Query number must be 1–6.")
    actor = active(cur, actor_id)
    if number == 5 and not actor["is_admin"]:
        raise RuleViolation("An active administrator is required.")
    parameters = dict(task_id=None, assignment_id=None, pattern="%", category_id=None, minimum=None, maximum=None, offset=0)
    parameters.update(values)
    parameters["user_id"] = actor_id  # Caller cannot override privacy identity.
    cur.execute(statements()[number - 1], parameters)
    return cur.fetchall()


def search_tasks(cur, pattern, page, category=None, minimum=None, maximum=None, sort="newest"):
    # Only trusted SQL fragments are selected; all user values remain bound.
    orders = {
        "newest": "t.published_at DESC,t.task_id DESC", "budget_low": "t.budget ASC,t.task_id ASC",
        "budget_high": "t.budget DESC,t.task_id DESC",
    }
    if sort not in orders:
        raise RuleViolation("Choose a supported sort order.")
    params = dict(pattern=pattern, category_id=category, minimum=minimum, maximum=maximum, offset=(page - 1) * 20)
    base = statements()[2].split("ORDER BY t.published_at")[0]
    cur.execute("SELECT count(*) AS total FROM (" + base + ") matched", params)
    total = cur.fetchone()["total"]
    cur.execute(base + "ORDER BY " + orders[sort] + " LIMIT 20 OFFSET %(offset)s", params)
    return cur.fetchall(), total
