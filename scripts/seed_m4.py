#Code below belongs to the end of file insert your code above this line.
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
