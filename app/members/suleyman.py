# Tables: tasks, categories. User 4 creates a draft in category 3.
from datetime import datetime
from app.members.common import active, text, amount
from app.services.acceptance import RuleViolation


def create_draft(cur, actor_id, category_id, title, description, budget, deadline):
    active(cur, actor_id)
    title, description = text(title, "Title", 160), text(description, "Description", 10000)
    budget = amount(budget)
    if not isinstance(deadline, datetime) or deadline.tzinfo is None or deadline.utcoffset() is None:
        raise RuleViolation("Deadline must include a timezone.")
    cur.execute("SELECT is_active FROM categories WHERE category_id=%s FOR SHARE", (category_id,))
    category = cur.fetchone()
    cur.execute("SELECT clock_timestamp() AS now")
    if not category or not category["is_active"] or deadline <= cur.fetchone()["now"]:
        raise RuleViolation("Choose an active category and a future deadline.")
    cur.execute(
        """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline)
                   VALUES(%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor_id, category_id, title, description, budget, deadline),
    )
    return cur.fetchone()


def read_categories(cur):
    cur.execute("SELECT category_id,name FROM categories WHERE is_active ORDER BY name")
    return cur.fetchall()