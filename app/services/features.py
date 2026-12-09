from datetime import datetime, timezone
from urllib.parse import urlsplit
from app.members.common import active, text, amount
from app.services.acceptance import RuleViolation


def integer(value, label="Identifier", minimum=1, maximum=9223372036854775807):
    try:
        if isinstance(value, bool):
            raise ValueError()
        result = int(str(value))
        if not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise RuleViolation(f"{label} must be between {minimum} and {maximum}.") from None


def deadline(value):
    try:
        result = datetime.fromisoformat(value)
        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)
        return result
    except (ValueError, TypeError):
        raise RuleViolation("Enter a valid deadline (UTC).") from None


def task_change(cur, actor, task_id, action, values):
    active(cur, actor)
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (task_id,))
    task = cur.fetchone()
    if not task or task["owner_id"] != actor:
        raise RuleViolation("Only the task owner can change it.")
    cur.execute("SELECT 1 FROM assignments WHERE task_id=%s", (task_id,))
    if cur.fetchone():
        raise RuleViolation("Accepted task terms cannot be changed.")
    if action == "delete":
        if task["status"] != "draft":
            raise RuleViolation("Only unused draft tasks can be deleted.")
        cur.execute("DELETE FROM tasks WHERE task_id=%s", (task_id,))
        return
    if action == "close":
        if task["status"] not in ("draft", "open"):
            raise RuleViolation("Task is already closed.")
        cur.execute("UPDATE proposals SET status='rejected',updated_at=clock_timestamp() WHERE task_id=%s AND status='pending'", (task_id,))
        cur.execute("UPDATE tasks SET status='closed',updated_at=clock_timestamp() WHERE task_id=%s", (task_id,))
        return
    if task["status"] not in ("draft", "open"):
        raise RuleViolation("Closed tasks cannot be reopened or edited.")
    if action == "edit":
        category = integer(values.get("category_id"))
        due = deadline(values.get("deadline"))
        cur.execute("SELECT is_active FROM categories WHERE category_id=%s FOR SHARE", (category,))
        cat = cur.fetchone()
        cur.execute("SELECT clock_timestamp() AS now")
        now = cur.fetchone()["now"]
        if not cat or not cat["is_active"] or due <= now:
            raise RuleViolation("Choose an active category and a future deadline.")
        cur.execute(
            """UPDATE tasks SET category_id=%s,title=%s,description=%s,budget=%s,deadline=%s,
          updated_at=clock_timestamp() WHERE task_id=%s""",
            (
                category, text(values.get("title"), "Title", 160), text(values.get("description"), "Description", 10000),
                amount(values.get("budget")), due, task_id,
            ),
        )
    elif action == "publish":
        cur.execute("SELECT is_active FROM categories WHERE category_id=%s FOR SHARE", (task["category_id"],))
        cat = cur.fetchone()
        cur.execute("SELECT clock_timestamp() AS now")
        now = cur.fetchone()["now"]
        if task["status"] != "draft" or task["is_hidden"] or not cat["is_active"] or task["deadline"] <= now:
            raise RuleViolation("A visible draft with an active category and future deadline is required.")
        cur.execute(
            "UPDATE tasks SET status='open',published_at=clock_timestamp(),updated_at=clock_timestamp() WHERE task_id=%s", (task_id,)
        )
    else:
        raise RuleViolation("Unknown task action.")


def proposal_change(cur, actor, proposal_id, action, values):
    active(cur, actor)
    cur.execute("SELECT task_id FROM proposals WHERE proposal_id=%s", (proposal_id,))
    ref = cur.fetchone()
    if not ref:
        raise RuleViolation("Proposal not found.")
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (ref["task_id"],))
    task = cur.fetchone()
    cur.execute("SELECT * FROM proposals WHERE proposal_id=%s FOR UPDATE", (proposal_id,))
    proposal = cur.fetchone()
    if proposal["freelancer_id"] != actor or proposal["status"] != "pending":
        raise RuleViolation("Only your pending proposal can be changed.")
    if action == "withdraw":
        cur.execute("UPDATE proposals SET status='withdrawn',updated_at=clock_timestamp() WHERE proposal_id=%s", (proposal_id,))
    elif action == "edit":
        cur.execute("SELECT clock_timestamp() AS now")
        if task["status"] != "open" or task["is_hidden"] or task["deadline"] <= cur.fetchone()["now"]:
            raise RuleViolation("Task is unavailable.")
        cur.execute(
            """UPDATE proposals SET proposed_amount=%s,estimated_days=%s,message=%s,updated_at=clock_timestamp()
          WHERE proposal_id=%s""",
            (
                amount(values.get("price")), integer(values.get("days"), "Duration", 1, 3650), text(values.get("message"), "Message", 5000),
                proposal_id,
            ),
        )
    else:
        raise RuleViolation("Unknown proposal action.")
    return task["task_id"]
    
def category_change(cur, actor, action, values, category_id=None):
    user = active(cur, actor)
    if not user["is_admin"]:
        raise RuleViolation("Administrator access required.")
    if action == "create":
        cur.execute("INSERT INTO categories(name) VALUES(%s)", (text(values.get("name"), "Category", 80),))
        return
    cur.execute("SELECT * FROM categories WHERE category_id=%s FOR UPDATE", (category_id,))
    cat = cur.fetchone()
    if not cat:
        raise RuleViolation("Category not found.")
    if action == "delete":
        cur.execute("DELETE FROM categories WHERE category_id=%s", (category_id,))
    elif action == "edit":
        cur.execute(
            "UPDATE categories SET name=%s,is_active=%s WHERE category_id=%s",
            (text(values.get("name"), "Category", 80), values.get("is_active") == "on", category_id),
        )
    else:
        raise RuleViolation("Unknown category action.")
