"""Assigned tables: proposals, assignment_events. Prepared reference."""

from app.members.common import active, text, amount
from app.services.acceptance import RuleViolation


def create_proposal(cur, actor_id, task_id, price, days, message, *, task_version=None):
    active(cur, actor_id)
    price = amount(price)
    message = text(message, "Message", 5000)
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650:
        raise RuleViolation("Duration must be an integer from 1 to 3650 days.")
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (task_id,))
    task = cur.fetchone()
    cur.execute("SELECT clock_timestamp() AS now")
    now = cur.fetchone()["now"]
    if not task or task["owner_id"] == actor_id or task["status"] != "open" or task["is_hidden"] or task["deadline"] <= now:
        raise RuleViolation("Choose an available task belonging to another user.")
    if task_version is not None and task_version != task["updated_at"].isoformat():
        raise RuleViolation("The brief has changed. Reload the task and review the new terms before bidding.")
    cur.execute("SELECT 1 FROM proposals WHERE task_id=%s AND freelancer_id=%s", (task_id, actor_id))
    if cur.fetchone():
        raise RuleViolation("Only one lifetime offer per freelancer and task is allowed.")
    cur.execute(
        """INSERT INTO proposals(task_id,freelancer_id,proposed_amount,estimated_days,message)
                   VALUES(%s,%s,%s,%s,%s) RETURNING *""",
        (task_id, actor_id, price, days, message),
    )
    return cur.fetchone()


def read_history(cur, actor_id, assignment_id):
    active(cur, actor_id)
    cur.execute(
        """SELECT h.* FROM assignment_history h JOIN assignments a USING(assignment_id)
                   JOIN tasks t ON t.task_id=a.task_id JOIN proposals p ON p.proposal_id=a.proposal_id
                   WHERE h.assignment_id=%s AND %s IN (t.owner_id,p.freelancer_id) ORDER BY h.event_id""",
        (assignment_id, actor_id),
    )
    return cur.fetchall()
