"""Explicit event facts; no actor is guessed by a view."""

TRANSITIONS = {
    "accepted": (None, "accepted"), "started": ("accepted", "in_progress"), "delivery": ("in_progress", "submitted"),
    "revision": ("submitted", "in_progress"), "completed": ("submitted", "completed"), "cancelled": ("accepted", "cancelled"),
    "payment_created": (None, "pending"), "payment_held": ("pending", "held"), "payment_paid": ("held", "paid"),
    "payment_cancelled": ("pending", "cancelled"), "payment_refunded": ("held", "refunded"),
}


def append_event(cur, assignment_id, actor_id, kind, *, note=None, delivery_url=None, related_delivery_id=None, created_at=None):
    """Internal helper. The calling service checks permission and locks the agreement.

    created_at is for deterministic historical fixtures only, never a form value.
    """
    old, new = TRANSITIONS[kind]
    cur.execute(
        """INSERT INTO assignment_events
        (assignment_id,actor_id,event_type,old_state,new_state,note,
         delivery_url,related_delivery_id,created_at)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,COALESCE(%s,clock_timestamp()))
        RETURNING event_id""",
        (assignment_id, actor_id, kind, old, new, note, delivery_url, related_delivery_id, created_at),
    )
    return cur.fetchone()["event_id"]
