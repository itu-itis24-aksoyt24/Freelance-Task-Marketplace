# Tables: tasks, categories. User 4 creates a draft in category 3.
from db import connect

conn = connect()
cur = conn.cursor()
try:
    cur.execute("SELECT category_id, name FROM categories WHERE is_active ORDER BY category_id")
    print("Active categories (ID, name):")
    for row in cur.fetchall():
        print(row)
    cur.execute("""
        INSERT INTO tasks(owner_id, category_id, title, description, budget, deadline)
        SELECT u.user_id, c.category_id, %s, %s, %s, CURRENT_TIMESTAMP + INTERVAL '14 days'
        FROM users u CROSS JOIN categories c
        WHERE u.user_id = %s AND u.account_status = 'active'
          AND c.category_id = %s AND c.is_active
        RETURNING task_id, title, status
    """, ("Analyze a student survey", "Summarize the anonymized survey responses.", "1200.00", 4, 3))
    print("Created draft:", cur.fetchone())
    conn.commit()
    print("Committed successfully.")
except Exception:
    conn.rollback()
    raise
finally:
    cur.close()
    conn.close()
