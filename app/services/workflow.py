"""Agreement/payment foundation, not HTTP routes. All payments are simulations.

Web integration must supply actor_id from a validated session and protect POSTs
against CSRF. Never accept an actor_id supplied by a browser form.
"""

from urllib.parse import urlsplit

from app.db import transaction
from app.services.acceptance import RuleViolation
from app.services.history import append_event


def perform_action(cur, actor_id, assignment_id, action, *, note=None, delivery_url=None, delivery_id=None):
    """Apply one action in the caller's transaction; exceptions must propagate.

    Lock order: acting account -> task -> assignment. All state is rechecked
    under the locks. The accepted task/proposal references are immutable.
    """
    if action not in {"fund", "start", "deliver", "revise", "approve", "cancel"}:
        raise RuleViolation("Unknown assignment action.")
    cur.execute("SELECT account_status FROM users WHERE user_id=%s FOR SHARE", (actor_id,))
    actor = cur.fetchone()
    if not actor or actor["account_status"] != "active":
        raise RuleViolation("Active account required.")
    cur.execute("SELECT task_id FROM assignments WHERE assignment_id=%s", (assignment_id,))
    reference = cur.fetchone()
    if not reference:
        raise RuleViolation("Assignment not found.")
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (reference["task_id"],))
    task = cur.fetchone()
    cur.execute("SELECT * FROM assignments WHERE assignment_id=%s FOR UPDATE", (assignment_id,))
    agreement = cur.fetchone()
    cur.execute("SELECT freelancer_id FROM proposals WHERE proposal_id=%s", (agreement["proposal_id"],))
    worker = cur.fetchone()["freelancer_id"]
    required_actor = worker if action in {"start", "deliver"} else task["owner_id"]
    if actor_id != required_actor:
        raise RuleViolation("You cannot perform this action on this assignment.")
    state, payment = agreement["status"], agreement["payment_status"]
    if note is not None:
        if not isinstance(note, str) or "\x00" in note or not note.strip():
            raise RuleViolation("A supplied note must not be blank.")
        note = note.strip()
    if delivery_url is not None:
        if not isinstance(delivery_url, str) or len(delivery_url) > 2048:
            raise RuleViolation("Delivery URL must be at most 2048 characters.")
        try:
            parsed = urlsplit(delivery_url)
            valid = parsed.scheme.lower() in {"http", "https"} and parsed.hostname
            # Accessing port validates numeric syntax and the 0..65535 range.
            parsed.port
        except ValueError:
            valid = False
        if not valid or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in delivery_url):
            raise RuleViolation("Use a valid HTTP(S) delivery URL without spaces or control characters.")
    if action != "deliver" and delivery_url is not None:
        raise RuleViolation("A URL is only allowed when delivering work.")
    if action not in {"revise", "approve"} and delivery_id is not None:
        raise RuleViolation("A delivery reference is only allowed for a decision.")

    def event(kind, **values):
        return append_event(cur, assignment_id, actor_id, kind, **values)

    if action == "fund":
        if (state, payment) != ("accepted", "pending"):
            raise RuleViolation("Only an unfunded accepted agreement can be funded.")
        cur.execute("UPDATE assignments SET payment_status='held' WHERE assignment_id=%s", (assignment_id,))
        event("payment_held")
    elif action == "start":
        if (state, payment) != ("accepted", "held"):
            raise RuleViolation("Work must be accepted and funded before starting.")
        cur.execute("UPDATE assignments SET status='in_progress',started_at=clock_timestamp() WHERE assignment_id=%s", (assignment_id,))
        event("started")
    elif action == "deliver":
        if (state, payment) != ("in_progress", "held"):
            raise RuleViolation("Only funded work in progress can be delivered.")
        if note is None and delivery_url is None:
            raise RuleViolation("Provide a delivery note or URL.")
        cur.execute("UPDATE assignments SET status='submitted' WHERE assignment_id=%s", (assignment_id,))
        event("delivery", note=note, delivery_url=delivery_url)
    elif action in {"revise", "approve"}:
        if (state, payment) != ("submitted", "held"):
            raise RuleViolation("A funded submitted assignment is required.")
        cur.execute(
            """SELECT event_id FROM assignment_events
            WHERE assignment_id=%s AND event_type='delivery'
            ORDER BY event_id DESC LIMIT 1""",
            (assignment_id,),
        )
        latest = cur.fetchone()
        if not latest or delivery_id != latest["event_id"]:
            raise RuleViolation("Select the latest outstanding delivery.")
        cur.execute("SELECT 1 FROM assignment_events WHERE related_delivery_id=%s", (delivery_id,))
        if cur.fetchone():
            raise RuleViolation("This delivery already has a decision.")
        if action == "revise":
            if note is None:
                raise RuleViolation("Explain the requested revision.")
            cur.execute("UPDATE assignments SET status='in_progress' WHERE assignment_id=%s", (assignment_id,))
            event("revision", note=note, related_delivery_id=delivery_id)
        else:
            # Approval and simulated release succeed or fail together.
            cur.execute(
                """UPDATE assignments SET status='completed',payment_status='paid',
                completed_at=clock_timestamp() WHERE assignment_id=%s""",
                (assignment_id,),
            )
            event("completed", note=note, related_delivery_id=delivery_id)
            event("payment_paid")
    else:
        if state != "accepted" or payment not in {"pending", "held"}:
            raise RuleViolation("Cancellation is allowed only before work starts.")
        resulting_payment = "refunded" if payment == "held" else "cancelled"
        cur.execute(
            """UPDATE assignments SET status='cancelled',payment_status=%s,
            cancelled_at=clock_timestamp() WHERE assignment_id=%s""",
            (resulting_payment, assignment_id),
        )
        cur.execute("UPDATE tasks SET status='closed',updated_at=clock_timestamp() WHERE task_id=%s", (task["task_id"],))
        event("cancelled", note=note)
        event("payment_refunded" if payment == "held" else "payment_cancelled")
    cur.execute("SELECT * FROM assignments WHERE assignment_id=%s", (assignment_id,))
    return cur.fetchone()


def change_assignment(actor_id, assignment_id, action, dsn=None, **values):
    with transaction(dsn) as cur:
        return perform_action(cur, actor_id, assignment_id, action, **values)
