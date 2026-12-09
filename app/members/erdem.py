# Tables: profile_entries, reviews. User 4 adds a skill; read reviews for user 2.
from db import connect

conn = connect()
cur = conn.cursor()
try:
    cur.execute("""
        INSERT INTO profile_entries(user_id, entry_type, label)
        SELECT user_id, 'skill', %s FROM users
        WHERE user_id = %s AND account_status = 'active'
        ON CONFLICT DO NOTHING
        RETURNING entry_id, label
    """, ("Proofreading", 4))
    row = cur.fetchone()
    if row is None:
        print("No new skill: it already exists or the account is unavailable.")
    else:
        print("Created skill:", row)
    cur.execute("""
        SELECT r.review_id, r.rating, r.review_text, u.display_name
        FROM reviews r JOIN users u ON u.user_id = r.reviewer_id
        WHERE r.reviewee_id = %s ORDER BY r.review_id
    """, (2,))
    print("User 2 reviews (ID, rating, text, reviewer):")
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
