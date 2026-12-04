# Tables: reports, moderation_actions. User 4 reports public task 1.
from db import connect

conn = connect()
cur = conn.cursor()
try:
    cur.execute("""
        INSERT INTO reports(reporter_id, target_task_id, reason)
        SELECT u.user_id, t.task_id, %s
        FROM users u CROSS JOIN tasks t
        WHERE u.user_id = %s AND u.account_status = 'active'
          AND t.task_id = %s AND t.published_at IS NOT NULL AND NOT t.is_hidden
        RETURNING report_id, status, reason
    """, ("Please clarify the requested translation scope.", 4, 1))
    print("Created report:", cur.fetchone())
    cur.execute("""
        SELECT r.report_id, r.status, m.action_type, m.reason
        FROM reports r LEFT JOIN moderation_actions m ON m.report_id = r.report_id
        WHERE r.reporter_id = %s ORDER BY r.report_id, m.action_id
    """, (4,))
    print("User 4 reports (ID, status, action, decision):")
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
