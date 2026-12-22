"""Build the full fictional M4 dataset in one transaction, in a fresh database."""
import os
import random
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from app.services.history import append_event
from scripts.seed_content import FEATURED, MESSAGES, NAMES, SERVICES, STUDIOS, SURNAMES
from scripts.seed_demo import TABLES

TARGETS = dict(zip(TABLES, [250, 10, 1500, 5000, 300, 1500, 900, 120, 80, 70]))
DEMO = [
    ("client", "Deniz Yılmaz"), ("freelancer", "Ece Demir"), ("other", "Mert Kaya"),
    ("newcomer", "Selin Aydın"), ("secondclient", "Arda Can"), ("admin", "Demo Moderator"),
    ("suspended", "Umut Yalın"),
]
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)


def insert(cur, statement, params):
    # All callers supply fixed SQL. Identity values need not start at 1.
    cur.execute(statement, params)
    return cur.fetchone()["id"]


def accounts(cur, now, password):
    users = []
    for i in range(250):
        email, name = DEMO[i] if i < len(DEMO) else (f"member{i:03}", f"{NAMES[i % 25]} {SURNAMES[i // 25]}")
        admin = i == 5 or i >= 246
        skills = SERVICES[i % 10][1]
        bio = "Marketplace moderator." if admin else f"I work on {skills[0].lower()} and {skills[1].lower()} projects."
        if i in (1, 2, 3):
            skills = SERVICES[0][1]
            bio = "Turkish and English translator specializing in cultural publications."
        uid = insert(cur, """INSERT INTO users(email,display_name,biography,is_admin,password_hash,created_at)
                    VALUES(%s,%s,%s,%s,%s,%s) RETURNING user_id AS id""",
                     (email + "@example.com", name, bio, admin, generate_password_hash(password), now - (400-i)*DAY))
        users.append(uid)
        if i < 226 and not admin:
            for label in skills:
                cur.execute("INSERT INTO profile_entries(user_id,entry_type,label) VALUES(%s,'skill',%s)", (uid, label))
            cur.execute("""INSERT INTO profile_entries(user_id,entry_type,label,url)
                        VALUES(%s,'portfolio',%s,%s)""", (uid, f"{skills[0]} samples", f"https://example.com/portfolio/{i}"))
    return users


def agreement(cur, number, item, client, winner, when, state):
    worker, offer, price, days = winner
    started = when + HOUR if state in ("in_progress", "submitted", "completed") else None
    completed = when + 3*DAY if state == "completed" else None
    cancelled = when + HOUR if state == "cancelled" else None
    money = "held"
    if completed:
        money = "paid"
    elif cancelled:
        money = "refunded" if number < 290 else "cancelled"
    elif state == "accepted" and number < 140:
        money = "pending"
    aid = insert(cur, """INSERT INTO assignments(task_id,proposal_id,agreed_amount,agreed_duration_days,
                 status,payment_status,accepted_at,started_at,completed_at,cancelled_at)
                 VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING assignment_id AS id""",
                 (item, offer, price, days, state, money, when, started, completed, cancelled))

    def event(kind, elapsed, **values):
        return append_event(cur, aid, kind, created_at=when + elapsed, **values)

    event("accepted", 0*HOUR)
    event("payment_created", 0*HOUR)
    if money in ("held", "refunded", "paid"):
        event("payment_held", HOUR/2)
    if cancelled:
        event("cancelled", HOUR, note="The client cancelled before work started.")
        event("payment_" + money, HOUR)
    if not started:
        return
    event("started", HOUR)
    # 50 completed, 10 in progress and 25 submitted agreements have a revision.
    revision = number < 50 or 180 <= number < 190 or 240 <= number < 265
    if revision:
        first = event("delivery", 8*HOUR, note="Here is the first version for review.")
        event("revision", 10*HOUR, related_delivery_id=first, note="Please update the credits and use the revised title.")
    if state == "in_progress":
        return
    latest = event("delivery", DAY, note="Updated title and credits." if revision else "Files are ready for review.",
                   delivery_url=f"https://example.com/deliveries/{aid}")
    if completed:
        event("completed", 3*DAY, related_delivery_id=latest)
        event("payment_paid", 3*DAY)
        # 50 pairs, 20 single reviews and 10 completed jobs awaiting feedback.
        for sender, recipient, comment in [
            (client, worker, "The delivery matched the brief and arrived on schedule."),
            (worker, client, "Clear scope and helpful feedback during the project."),
        ]:
            if number >= 70 or (number >= 50 and sender == worker):
                continue
            rating = [5, 4, 5, 5, 3, 4, 5][number % 7]
            if rating == 3:
                comment = "The outcome was useful, although the scope took several messages to clarify."
            cur.execute("""INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text,created_at)
                        VALUES(%s,%s,%s,%s,%s,%s)""", (aid, sender, recipient, rating, comment, completed + HOUR))


def listings(cur, users, categories, now, rng):
    ids = []
    states = ["completed"]*80 + ["accepted"]*100 + ["in_progress"]*60 + ["submitted"]*40 + ["cancelled"]*20
    # Keep the demo accounts free of unrelated generated work.
    people = users[11:246]
    for i in range(1500):
        n = i - 1000
        state = states[n] if 0 <= n < 300 else None
        draft = 1300 <= i < 1400
        closed = 1400 <= i < 1480
        owner = rng.choice(people)
        category = i % 10
        _, _, base, titles, instructions = SERVICES[category]
        title = titles[i // 10 % 5] + " for " + STUDIOS[i // 50]
        brief = f"{instructions} We will provide a reference pack from {STUDIOS[i // 50]} before work begins."
        budget = base + 100*rng.randrange(2, 25)
        if i < len(FEATURED):
            category, title, brief, budget = FEATURED[i]
        if i == 0 or i == 1300 or n in (0, 75, 80, 140, 180, 240, 280):
            owner = users[0]
        if i == 1300:
            title = "Translate a gallery guide"
        if n == 75:
            category, title = 0, "Translate the Hilltop Museum visitor map"
            brief = "Prepare an English map legend and bilingual gallery labels for the new west wing."
        status = "draft" if draft else "open"
        if state:
            status = "closed" if state == "cancelled" else "assigned"
        elif closed:
            status = "closed"

        created = now - (5 + i % 21)*DAY
        published = created + HOUR
        if i < 1000:
            published = now - timedelta(minutes=90 + i*21)
            created = published - HOUR
        if state:
            created = now - (10 + n % 45)*DAY if state in ("completed", "cancelled") else now - 4*DAY
            published = created + HOUR
        deadline = published + 7*DAY if state or closed else now + (8 + i % 24)*DAY
        if closed:
            deadline = published + 3*DAY
        decision = published + DAY
        updated = created if draft else published
        if state or closed:
            updated = decision + HOUR if state == "cancelled" else decision
        tid = insert(cur, """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,
                     created_at,published_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING task_id AS id""",
                     (owner, categories[category], title, brief, budget, deadline, status, created, None if draft else published, updated))
        ids.append(tid)
        if draft:
            continue
        count = [3, 5, 4, 2, 1, 6, 7, 0][i % 8] if i < 1000 else 4 if state else 3
        specialists = [u for index, u in enumerate(users) if index >= 11 and index < 226 and index % 10 == category and u != owner]
        bidders = rng.sample(specialists, count)
        if i == 0:
            bidders[:2] = users[1:3]
        if state and owner == users[0]:
            bidders[0] = users[1]
        for j, worker in enumerate(bidders):
            status = "pending"
            if state:
                status = "accepted" if j == 0 else "rejected"
            elif closed:
                status = "rejected"
            elif j == 2 and i % 5 == 1:
                status = "withdrawn"
            price = budget * rng.randint(76, 105) // 100
            days = rng.randint(3, 9)
            placed = published + timedelta(minutes=8 + 10*j)
            changed = decision if state or closed else placed + timedelta(minutes=5)
            pid = insert(cur, """INSERT INTO proposals(task_id,freelancer_id,proposed_amount,estimated_days,message,
                         status,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING proposal_id AS id""",
                         (tid, worker, price, days, rng.choice(MESSAGES), status, placed, changed))
            if j == 0:
                winner = (worker, pid, price, days)
        if state:
            agreement(cur, n, tid, owner, winner, decision, state)
    return ids


def moderation(cur, users, tasks, now):
    admins = [users[5], *users[246:]]
    for kind in ("listing", "account"):
        for i in range(40):
            reporter = users[3] if i == 25 else users[50 + i]
            user = task = None
            actions = []
            if kind == "listing":
                task = tasks[1480+i] if i < 20 else tasks[30+i] if i < 25 else tasks[56 + i % 8]
                reason = ["Please check the listing for unclear scope.", "The description may be missing key requirements."][i % 2]
                if i < 25:
                    actions = ["hide"]
                    if i >= 20:
                        actions.append("restore")
            else:
                user = users[6+i] if i < 25 else users[32 + i % 7]
                reason = ["Please check this profile for duplicate entries.", "The portfolio attribution needs review."][i % 2]
                if i < 20:
                    actions = ["suspend"]
                    if i >= 5:
                        actions.append("reactivate")
                elif i < 25:
                    actions = ["dismiss"]
            filed = now - (65-i)*timedelta(minutes=5)
            report = insert(cur, """INSERT INTO reports(reporter_id,target_user_id,target_task_id,reason,status,created_at)
                            VALUES(%s,%s,%s,%s,%s,%s) RETURNING report_id AS id""",
                            (reporter, user, task, reason, "resolved" if actions else "open", filed))
            for step, action in enumerate(actions):
                at = filed + (step+1)*HOUR
                if task:
                    cur.execute("UPDATE tasks SET is_hidden=%s,updated_at=%s WHERE task_id=%s", (action == "hide", at, task))
                elif action != "dismiss":
                    account = "suspended" if action == "suspend" else "active"
                    cur.execute("UPDATE users SET account_status=%s WHERE user_id=%s", (account, user))
                explanation = {
                    "hide": "Hidden while we verify the requested deliverables.",
                    "restore": "The owner clarified the scope.",
                    "suspend": "Temporarily suspended pending ownership confirmation.",
                    "reactivate": "The portfolio owner confirmed attribution.",
                    "dismiss": "No duplicate content was found.",
                }[action]
                cur.execute("""INSERT INTO moderation_actions(report_id,admin_id,action_type,reason,created_at)
                            VALUES(%s,%s,%s,%s,%s)""", (report, admins[i % 5], action, explanation, at))


def verify_distribution(cur):
    """Check the planned state mix before committing a new demonstration database."""
    cur.execute("""
        SELECT count(*) FILTER (WHERE status='open' AND NOT is_hidden AND deadline>now()) AS visible,
               count(*) FILTER (WHERE status='open' AND is_hidden) AS hidden,
               count(*) FILTER (WHERE status='draft') AS drafts,
               count(*) FILTER (WHERE status='closed') AS closed
        FROM tasks
    """)
    if dict(cur.fetchone()) != {"visible": 1000, "hidden": 20, "drafts": 100, "closed": 100}:
        raise ValueError("Unexpected task distribution")
    cur.execute("SELECT status,count(*) AS n FROM assignments GROUP BY status")
    expected = {"accepted": 100, "in_progress": 60, "submitted": 40, "completed": 80, "cancelled": 20}
    if {r["status"]: r["n"] for r in cur.fetchall()} != expected:
        raise ValueError("Unexpected assignment distribution")
    cur.execute("""
        SELECT (SELECT count(*) FROM users WHERE is_admin) AS admins,
               (SELECT count(*) FROM users WHERE account_status='suspended') AS suspended,
               (SELECT count(*) FROM categories WHERE is_active) AS active_categories,
               (SELECT count(*) FROM reports WHERE status='open') AS open_reports,
               (SELECT count(*) FROM reports WHERE target_user_id IS NOT NULL) AS user_reports,
               (SELECT count(*) FROM proposals WHERE status='accepted') AS accepted_offers
    """)
    expected = dict(admins=5, suspended=5, active_categories=8, open_reports=30, user_reports=40, accepted_offers=300)
    if dict(cur.fetchone()) != expected:
        raise ValueError("Unexpected user, category, report or proposal distribution")


def seed(dsn=None):
    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(16)
    if not 10 <= len(password) <= 128 or not password.strip():
        raise ValueError("Use a demo password between 10 and 128 characters.")
    with transaction(dsn) as cur:
        for table in TABLES:
            cur.execute("SELECT 1 FROM " + table + " LIMIT 1")
            if cur.fetchone():
                raise ValueError("Use an empty M4 database. Existing data was left untouched.")
        now = datetime.now(timezone.utc)
        print("Creating 250 accounts with individually salted passwords...", flush=True)
        users = accounts(cur, now, password)
        categories = [insert(cur, "INSERT INTO categories(name,created_at) VALUES(%s,%s) RETURNING category_id AS id",
                             (service[0], now - 130*DAY)) for service in SERVICES]
        tasks = listings(cur, users, categories, now, random.Random(302))
        moderation(cur, users, tasks, now)
        cur.execute("UPDATE categories SET is_active=false WHERE category_id=ANY(%s)", (categories[-2:],))
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        verify_distribution(cur)
        for table, expected in TARGETS.items():
            cur.execute("SELECT count(*) AS n FROM " + table)
            if cur.fetchone()["n"] != expected:
                raise ValueError(f"Unexpected number of rows in {table}. Rolling back.")
    print("Committed:", TARGETS)
    print("Local demo website password:", password)
    print("Use client@example.com, freelancer@example.com, newcomer@example.com or admin@example.com.")
    print("Sample accounts and payments are fictional. Keep this server local.")


if __name__ == "__main__":
    seed()
