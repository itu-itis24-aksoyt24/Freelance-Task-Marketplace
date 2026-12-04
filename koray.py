
from db import connect

conn = connect()
cur = conn.cursor()
try:
    cur.execute("""
        INSERT INTO proposals(task_id, freelancer_id, proposed_amount, estimated_days, message)
        SELECT t.task_id, u.user_id, %s, %s, %s
        FROM tasks t CROSS JOIN users u
        WHERE t.task_id = %s AND u.user_id = %s
          AND u.account_status = 'active' AND t.owner_id <> u.user_id
          AND t.status = 'open' AND NOT t.is_hidden AND t.deadline > CURRENT_TIMESTAMP
        ON CONFLICT (task_id, freelancer_id) DO NOTHING
        RETURNING proposal_id, proposed_amount, status
    """, ("850.00", 3, "I can translate and proofread this brochure.", 1, 4))
    row = cur.fetchone()
    if row is None:
        print("No new offer: it already exists or the task/account is unavailable.")
    else:
        print("Created proposal:", row)
    cur.execute("""
        SELECT event_id, event_type, note FROM assignment_events
        WHERE assignment_id = %s ORDER BY event_id
    """, (1,))
    print("Assignment 1 events (ID, type, note):")
    for row in cur.fetchall():
        print(row)
    conn.commit()
    print("Committed successfully.")
except Exception:
    conn.rollback()
    raise
finally:
    cur.close()
    conn.close()
