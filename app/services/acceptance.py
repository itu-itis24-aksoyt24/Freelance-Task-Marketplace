"""Reference service, not a public endpoint. actor_id must come from the session.
All other task/proposal writers must use the same task-first lock convention
(after account locks). Never swallow an exception inside transaction().
"""

from app.db import transaction
from app.services.history import append_event


class RuleViolation(Exception):
    pass


def accept_proposal(actor_id, task_id, proposal_id, dsn=None, *, version=None):
    with transaction(dsn) as cur:
        return accept_in_transaction(cur, actor_id, task_id, proposal_id, version=version)


def accept_in_transaction(cur, actor_id, task_id, proposal_id, *, version=None):
    """Internal variant for repeatable rollback demonstrations. Do not swallow errors."""
    cur.execute("SELECT freelancer_id FROM proposals WHERE proposal_id=%s AND task_id=%s", (proposal_id, task_id))
    candidate = cur.fetchone()
    if not candidate:
        raise RuleViolation("Proposal does not belong to this task.")
    for user_id in sorted({actor_id, candidate["freelancer_id"]}):
        cur.execute("SELECT account_status FROM users WHERE user_id=%s FOR SHARE", (user_id,))
        account = cur.fetchone()
        if not account or account["account_status"] != "active":
            raise RuleViolation("Client and freelancer must have active accounts.")
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (task_id,))
    task = cur.fetchone()
    if not task or task["owner_id"] != actor_id:
        raise RuleViolation("Only the task owner can accept an offer.")
    cur.execute("SELECT clock_timestamp() AS now")
    now = cur.fetchone()["now"]
    if task["status"] != "open" or task["is_hidden"] or task["deadline"] <= now:
        raise RuleViolation("Task is not available for acceptance.")
    cur.execute("SELECT 1 FROM assignments WHERE task_id=%s", (task_id,))
    if cur.fetchone():
        raise RuleViolation("Task already has an agreement.")
    cur.execute("SELECT * FROM proposals WHERE proposal_id=%s AND task_id=%s FOR UPDATE", (proposal_id, task_id))
    proposal = cur.fetchone()
    if not proposal or proposal["status"] != "pending" or proposal["freelancer_id"] == actor_id:
        raise RuleViolation("A pending offer from another user is required.")
    # Compare after locking the offer. The amount always comes from PostgreSQL.
    if version is not None and version != proposal["updated_at"].isoformat():
        raise RuleViolation("The proposal has changed. Reload the task and review the updated terms.")
    cur.execute(
        """INSERT INTO assignments(task_id,proposal_id,agreed_amount,agreed_duration_days)
                   VALUES(%s,%s,%s,%s) RETURNING assignment_id""",
        (task_id, proposal_id, proposal["proposed_amount"], proposal["estimated_days"]),
    )
    assignment_id = cur.fetchone()["assignment_id"]
    cur.execute("UPDATE proposals SET status='accepted',updated_at=clock_timestamp() WHERE proposal_id=%s", (proposal_id,))
    cur.execute("UPDATE proposals SET status='rejected',updated_at=clock_timestamp() WHERE task_id=%s AND status='pending'", (task_id,))
    cur.execute("UPDATE tasks SET status='assigned',updated_at=clock_timestamp() WHERE task_id=%s", (task_id,))
    append_event(cur, assignment_id, actor_id, "accepted")
    append_event(cur, assignment_id, actor_id, "payment_created")
    return assignment_id
