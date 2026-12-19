"""Populate a fresh database atomically with fictional data and valid workflows."""

import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from app.members import suleyman, koray, baris
from app.services.acceptance import accept_in_transaction
from app.services.workflow import perform_action
from app.services.features import leave_review, moderate, task_change
from scripts.seed_demo import seed, TABLES


def seed_m3(dsn=None):
    with transaction(dsn) as cur:
        _, password = seed(cursor=cur)
        users = []
        names = [
            "Ada Kaya", "Bora Demir", "Ceren Deniz", "Derya Acar", "Efe Yildiz", "Elif Arslan", "Emre Cetin", "Eylul Aslan", "Ipek Aksoy",
            "Kaan Aydin", "Lale Yilmaz", "Mina Gunes", "Murat Tekin", "Nehir Yildirim", "Ozan Can", "Pelin Ozturk", "Rana Kurt",
            "Sarp Ergin", "Seda Akin", "Selim Uzun", "Simge Oz", "Tuna Yavuz", "Yagiz Toprak", "Zeynep Eren",
        ]
        for n, name in enumerate(names, 1):
            cur.execute(
                "INSERT INTO users(email,password_hash,display_name,biography) VALUES(%s,%s,%s,%s) RETURNING user_id",
                (f"member{n:02}@example.com", generate_password_hash(password), name, "Available for clearly scoped freelance projects."),
            )
            uid = cur.fetchone()["user_id"]
            users.append(uid)
            cur.execute(
                "INSERT INTO profile_entries(user_id,entry_type,label) VALUES(%s,'skill',%s)",
                (uid, ["Translation", "Editing", "Web design", "Data analysis"][n % 4]),
            )
            if n % 6 == 0:
                cur.execute(
                    "INSERT INTO profile_entries(user_id,entry_type,label,url) VALUES(%s,'portfolio','Selected work','https://example.com/portfolio')",
                    (uid,),
                )
        for name in ["Writing and Editing", "Presentation Design"]:
            cur.execute("INSERT INTO categories(name) VALUES(%s)", (name,))
        cur.execute("SELECT category_id FROM categories ORDER BY category_id")
        categories = [r["category_id"] for r in cur.fetchall()]
        briefs = [
            ("Translate a community newsletter", "Translate the 800-word newsletter into English.", 0),
            ("Build a tutor contact page", "Create a responsive page with contact information.", 1),
            ("Design a book club poster", "Produce a printable poster and a web preview.", 2),
            ("Summarize workshop feedback", "Clean anonymous feedback and summarize key findings.", 3),
            ("Proofread an exhibition guide", "Edit spelling and consistency in a short visitor guide.", 4),
            ("Prepare a science presentation", "Turn the supplied outline into twelve clear slides.", 5),
        ]
        scenarios = ["pending", "held", "in_progress", "submitted", "completed", "refunded", "cancelled", "revision"]
        task_ids = []
        for i in range(60):
            owner = users[i % 24]
            worker = users[(i + 1) % 24]
            rival = users[(i + 2) % 24]
            title, brief, category = briefs[i % len(briefs)]
            task = suleyman.create_draft(
                cur, owner, categories[category], f"{title} — brief {i+1}", brief, 500 + 50 * i,
                datetime.now(timezone.utc) + timedelta(days=30),
            )
            tid = task["task_id"]
            task_ids.append(tid)
            task_change(cur, owner, tid, "publish", {})
            offer = koray.create_proposal(
                cur, worker, tid, 450 + 50 * i, 3 + i % 5, "I will deliver the agreed brief and include one review round."
            )
            koray.create_proposal(cur, rival, tid, 480 + 50 * i, 4 + i % 5, "I can provide a documented result within the proposed time.")
            if i >= 24:
                continue
            a = accept_in_transaction(cur, owner, tid, offer["proposal_id"])
            scenario = scenarios[i % 8]
            if scenario == "pending":
                continue
            if scenario == "cancelled":
                perform_action(cur, owner, a, "cancel")
                continue
            perform_action(cur, owner, a, "fund")
            if scenario == "held":
                continue
            if scenario == "refunded":
                perform_action(cur, owner, a, "cancel")
                continue
            perform_action(cur, worker, a, "start")
            if scenario == "in_progress":
                continue
            perform_action(
                cur, worker, a, "deliver", note="Deliverable prepared according to the agreed brief.",
                delivery_url="https://example.com/delivery",
            )
            cur.execute("SELECT max(event_id) AS id FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (a,))
            delivery = cur.fetchone()["id"]
            if scenario == "revision":
                perform_action(cur, owner, a, "revise", note="Please adjust the final section.", delivery_id=delivery)
            elif scenario == "completed":
                perform_action(cur, owner, a, "approve", delivery_id=delivery)
                leave_review(cur, owner, a, 5, "Delivered the agreed work clearly.")
                leave_review(cur, worker, a, 4, "Clear scope and useful feedback.")
        cur.execute("SELECT user_id FROM users WHERE email='admin@example.com'")
        admin = cur.fetchone()["user_id"]
        for i in range(12):
            report = baris.create_report(
                cur, users[(i + 3) % 24], "Please review the clarity of the advertised scope.", target_task_id=task_ids[24 + i]
            )
            if i < 6:
                moderate(cur, admin, report["report_id"], "dismiss", "The scope is sufficiently clear after review.")
            elif i == 6:
                moderate(cur, admin, report["report_id"], "hide", "Temporarily hidden for clarification.")
                moderate(cur, admin, report["report_id"], "restore", "The clarification has been reviewed.")
        counts = {}
        for table in TABLES:
            cur.execute("SELECT count(*) AS n FROM " + table)
            counts[table] = cur.fetchone()["n"]
    return counts, password


if __name__ == "__main__":
    counts, password = seed_m3()
    print("Starter seed committed:", counts)
    print("Local fixture account password:", password)
    print("Log in as client@example.com, freelancer@example.com, admin@example.com or member01@example.com.")
    print("Fictional data; no money moved. Do not use these shared fixture credentials in a public deployment.")
