# Tables: users, assignments. Demo user 4; client 1 owns seeded assignments.
from db import connect

conn = connect()
cur = conn.cursor()
try:
    cur.execute("""
        UPDATE users SET biography = %s
        WHERE user_id = %s AND account_status = 'active'
        RETURNING user_id, display_name, biography
    """, ("Available for translation and editing projects.", 4))
    print("Updated profile:", cur.fetchone())
    cur.execute("""
        SELECT a.assignment_id, a.status, a.agreed_amount
        FROM assignments a JOIN tasks t ON t.task_id = a.task_id
        WHERE t.owner_id = %s ORDER BY a.assignment_id
    """, (1,))
    print("Client 1 assignments (ID, status, amount):")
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

