"""Resolve the fictional demo accounts by full address and stay within their data."""


def demo_users(cur):
    names = ("client", "newcomer", "admin", "freelancer")
    emails = [name + "@example.com" for name in names]
    cur.execute("SELECT email,user_id FROM users WHERE email=ANY(%s)", (emails,))
    users = {r["email"].split("@")[0]: r["user_id"] for r in cur.fetchall()}
    if len(users) != len(names):
        raise ValueError("Demo accounts missing. Use a database populated by seed_m4.py.")
    return users


def sample_listing(cur, client, *, for_write=False):
    cur.execute("""SELECT task_id,title FROM tasks
                   WHERE owner_id=%s AND status='open' AND NOT is_hidden AND deadline>clock_timestamp()
                   ORDER BY (title='Translate a museum brochure') DESC, task_id LIMIT 1""", (client,))
    row = cur.fetchone()
    if not row:
        raise ValueError("No open demo listing. Publish a listing as client@example.com first.")
    if for_write and row["title"] != "Translate a museum brochure":
        raise ValueError("The museum example is unavailable. No changes were made.")
    return row["task_id"]


def sample_assignment(cur, client):
    cur.execute("""SELECT min(assignment_id) AS id FROM assignments
                   JOIN tasks USING(task_id) WHERE owner_id=%s""", (client,))
    return cur.fetchone()["id"]
