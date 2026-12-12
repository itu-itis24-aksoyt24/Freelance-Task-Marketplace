"""Assigned tables: profile_entries, reviews. Prepared reference."""

from app.members.common import active, text


def add_skill(cur, actor_id, label):
    active(cur, actor_id)
    label = text(label, "Skill", 120)
    cur.execute(
        """INSERT INTO profile_entries(user_id,entry_type,label)
                   VALUES(%s,'skill',%s) RETURNING *""",
        (actor_id, label),
    )
    return cur.fetchone()


def read_reviews(cur, user_id):
    cur.execute(
        """SELECT r.review_id,r.rating,r.review_text,u.display_name AS reviewer
                   FROM reviews r JOIN users u ON u.user_id=r.reviewer_id
                   WHERE r.reviewee_id=%s ORDER BY r.created_at DESC,r.review_id DESC""",
        (user_id,),
    )
    return cur.fetchall()
