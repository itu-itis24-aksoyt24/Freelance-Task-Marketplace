
"""Assigned tables: reports, moderation_actions. Prepared reference."""

from app.members.common import active, text
from app.services.acceptance import RuleViolation


def create_report(cur, actor_id, reason, target_user_id=None, target_task_id=None):
    active(cur, actor_id)
    reason = text(reason, "Reason", 5000)
    if (target_user_id is None) == (target_task_id is None):
        raise RuleViolation("Report exactly one account or task.")
    if target_user_id is not None:
        cur.execute("SELECT 1 FROM users WHERE user_id=%s", (target_user_id,))
    else:
        cur.execute("SELECT 1 FROM tasks WHERE task_id=%s AND published_at IS NOT NULL AND NOT is_hidden", (target_task_id,))
    if not cur.fetchone():
        raise RuleViolation("Report target is unavailable.")
    cur.execute(
        """INSERT INTO reports(reporter_id,target_user_id,target_task_id,reason)
                   VALUES(%s,%s,%s,%s) RETURNING *""",
        (actor_id, target_user_id, target_task_id, reason),
    )
    return cur.fetchone()


def read_own_decisions(cur, actor_id):
    active(cur, actor_id)
    cur.execute(
        """SELECT r.report_id,r.status,m.action_type,m.reason,m.created_at
                   FROM reports r LEFT JOIN moderation_actions m USING(report_id)
                   WHERE r.reporter_id=%s ORDER BY r.report_id,m.action_id""",
        (actor_id,),
    )
    return cur.fetchall()
