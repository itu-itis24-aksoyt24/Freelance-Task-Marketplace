"""Explicit event facts; no actor is guessed by a view."""

def append_event(cur, assignment_id, actor_id, kind, *, note=None, delivery_url=None, related_delivery_id=None, created_at=None):
    """Internal helper. The calling service checks permission and locks the agreement.

    created_at is for deterministic historical fixtures only, never a form value.
    """
    cur.execute(
        """INSERT INTO assignment_events
        (assignment_id,actor_id,event_type,note,
         delivery_url,related_delivery_id,created_at)
        VALUES(%s,%s,%s,%s,%s,%s,COALESCE(%s,clock_timestamp()))
        RETURNING event_id""",
        (assignment_id, actor_id, kind, note, delivery_url, related_delivery_id, created_at),
    )
    return cur.fetchone()["event_id"]
