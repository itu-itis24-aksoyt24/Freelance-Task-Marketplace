"""Assigned tables: users, assignments. Prepared reference; member must review/adapt."""

from app.members.common import active, text


def update_profile(cur, actor_id, display_name, biography):
    active(cur, actor_id, for_update=True)
    name = text(display_name, "Display name", 80)
    if not isinstance(biography, str) or "\x00" in biography or len(biography) > 5000:
        from app.services.acceptance import RuleViolation

        raise RuleViolation("Biography must be text of at most 5000 characters.")
    cur.execute(
        """UPDATE users SET display_name=%s, biography=%s
                   WHERE user_id=%s RETURNING user_id,display_name,biography""",
        (name, biography.strip(), actor_id),
    )
    return cur.fetchone()


def read_assignments(cur, actor_id):
    active(cur, actor_id)
    cur.execute(
        """SELECT a.* FROM assignments a JOIN tasks t USING(task_id)
                   JOIN proposals p ON p.proposal_id=a.proposal_id
                   WHERE %s IN (t.owner_id,p.freelancer_id) ORDER BY a.assignment_id""",
        (actor_id,),
    )
    return cur.fetchall()
