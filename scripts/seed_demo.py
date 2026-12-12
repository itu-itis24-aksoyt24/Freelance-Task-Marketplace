"""Coherent, fictional meeting dataset. Requires empty tables; commits atomically."""

from contextlib import nullcontext
import os
import secrets
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from werkzeug.security import generate_password_hash
from app.db import transaction
from app.services.history import append_event

TABLES = (
    "users", "categories", "tasks", "proposals", "assignments", "assignment_events", "profile_entries", "reviews", "reports",
    "moderation_actions",
)


def seed(dsn=None, cursor=None):
    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(18)
    now = datetime.now(timezone.utc)
    past = now - timedelta(days=20)
    with nullcontext(cursor) if cursor is not None else transaction(dsn) as cur:
        # Fixed identifiers only. No arbitrary user-provided table names.
        for table in TABLES:
            cur.execute("SELECT count(*) AS n FROM " + table)
            if cur.fetchone()["n"]:
                raise ValueError("Seed requires all ten tables to be empty. Nothing was changed.")

        def insert(query, args):
            cur.execute(query + " RETURNING *", args)
            return next(iter(cur.fetchone().values()))

        people = [
            ("client", "Deniz Yilmaz", False), ("freelancer", "Ece Demir", False), ("other", "Mert Kaya", False),
            ("newcomer", "Selin Aydin", False), ("secondclient", "Arda Can", False), ("admin", "Demo Moderator", True),
        ]
        u = {
            key: insert(
                "INSERT INTO users(email,password_hash,display_name,is_admin,created_at) VALUES(%s,%s,%s,%s,%s)",
                (key + "@example.com", generate_password_hash(password), name, admin, past - timedelta(days=30)),
            )
            for key, name, admin in people
        }
        categories = [
            insert("INSERT INTO categories(name) VALUES(%s)", (name,))
            for name in ["Translation", "Web Development", "Graphic Design", "Data Analysis"]
        ]
        titles = [
            "Translate a museum brochure", "Build a bakery landing page", "Design a community logo", "Clean a survey dataset",
            "Translate a student handbook", "Create an event poster", "Localize a restaurant menu", "Create a tutoring website",
            "Prepare a sales dashboard", "Design a podcast cover", "Translate an exhibition guide", "Draft a club website",
            "Unpublished photography brief", "Closed newsletter layout", "Hidden misleading listing",
        ]
        states = ["open"] * 6 + ["completed", "completed", "accepted", "in_progress", "submitted", "cancelled", "draft", "closed", "open"]
        taskids = []
        assignmentids = []
        for i, (title, state) in enumerate(zip(titles, states)):
            lifecycle = state in ("completed", "accepted", "in_progress", "submitted", "cancelled")
            taskstate = "closed" if state == "cancelled" else ("assigned" if lifecycle else state)
            created = past + timedelta(hours=i)
            published = None if state in ("draft", "closed") else created + timedelta(hours=1)
            task = insert(
                """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,
                        is_hidden,created_at,published_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    u["client"], categories[[0, 1, 2, 3, 0, 2, 0, 1, 3, 2, 0, 1, 2, 2, 1][i]], title,
                    "Provide the agreed deliverable and a short explanation of the work.", 1000 + i * 100, now + timedelta(days=30 + i),
                    taskstate, i == 14, created, published, now,
                ),
            )
            taskids.append(task)   
            if state in ("draft", "closed") or i == 14:
                continue
            offers = []
            for j, worker in enumerate(["freelancer", "other"]):
                offers.append(
                    insert(
                        """INSERT INTO proposals(task_id,freelancer_id,proposed_amount,message,estimated_days,
                                    status,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (
                            task, u[worker], 900 + i * 100 + j * 50, "I can deliver this work with a documented review.", 3 + j,
                            ("accepted" if j == 0 else "rejected") if lifecycle else "pending", created + timedelta(hours=2 + j), now,
                        ),
                    )
                )
            if not lifecycle:
                continue
            accepted = created + timedelta(days=1)
            started = accepted + timedelta(days=1) if state not in ("accepted", "cancelled") else None
            completed = accepted + timedelta(days=4) if state == "completed" else None
            cancelled = accepted + timedelta(hours=4) if state == "cancelled" else None
            payment = "paid" if completed else ("refunded" if cancelled else ("held" if started else "pending"))
            a = insert(
                """INSERT INTO assignments(task_id,proposal_id,agreed_amount,agreed_duration_days,status,payment_status,
                      accepted_at,started_at,completed_at,cancelled_at) VALUES(%s,%s,%s,3,%s,%s,%s,%s,%s,%s)""",
                (task, offers[0], 900 + i * 100, state, payment, accepted, started, completed, cancelled),
            )
            assignmentids.append(a)

            def event(kind, time, note=None, related=None, url=None):
                actor = u["freelancer"] if kind in ("started", "delivery") else u["client"]
                return append_event(cur, a, actor, kind, note=note, related_delivery_id=related, delivery_url=url, created_at=time)

            event("accepted", accepted)
            event("payment_created", accepted)
            if payment in ("held", "paid", "refunded"):
                event("payment_held", accepted + timedelta(hours=1))
            if started:
                event("started", started)
            if state in ("submitted", "completed"):
                d = event(
                    "delivery", accepted + timedelta(days=2), "Initial deliverable attached as a demonstration link.",
                    url="https://example.com/delivery",
                )
                if i == 6:
                    event("revision", accepted + timedelta(days=2, hours=2), "Please correct the final heading.", d)
                    d = event("delivery", accepted + timedelta(days=3), "Revised final heading.", url="https://example.com/revised")
                if completed:
                    event("completed", completed, related=d)
            if payment == "paid":
                event("payment_paid", completed)
            if cancelled:
                event("cancelled", cancelled)
                event("payment_refunded", cancelled)
            if completed:
                for reviewer, reviewee, rating, review in [
                    (u["client"], u["freelancer"], 5, "Clear delivery and prompt revisions."),
                    (u["freelancer"], u["client"], 4, "Clear brief and helpful feedback."),
                ]:
                    insert(
                        """INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text,created_at)
                           VALUES(%s,%s,%s,%s,%s,%s)""",
                        (a, reviewer, reviewee, rating, review, completed + timedelta(hours=2)),
                    )
        for user in ["client", "freelancer", "other", "newcomer"]:
            for kind, label, url in [
                ("skill", "English communication", None), ("portfolio", "Selected work", "https://example.com/portfolio"),
            ]:
                insert("INSERT INTO profile_entries(user_id,entry_type,label,url) VALUES(%s,%s,%s,%s)", (u[user], kind, label, url))
        for reporter, target_user, target_task, reason, status, action in [
            (u["other"], None, taskids[14], "The advertised description needs moderator review.", "resolved", "hide"),
            (u["freelancer"], None, taskids[0], "Please check whether the listing is misleading.", "open", None),
            (u["other"], u["secondclient"], None, "Potential duplicate account; please check.", "resolved", "dismiss"),
            (u["newcomer"], None, taskids[0], "Please clarify the requested scope.", "open", None),
        ]:
            report = insert(
                """INSERT INTO reports(reporter_id,target_user_id,target_task_id,reason,status,created_at)
                         VALUES(%s,%s,%s,%s,%s,%s)""",
                (reporter, target_user, target_task, reason, status, now - timedelta(days=1)),
            )
            if action:
                insert(
                    "INSERT INTO moderation_actions(report_id,admin_id,action_type,reason,old_state,new_state) VALUES(%s,%s,%s,%s,%s,%s)",
                    (
                        report, u["admin"], action, "Reviewed the complaint and recorded the decision.",
                        "visible" if action == "hide" else None, "hidden" if action == "hide" else None,
                    ),
                )
        counts = {}
        for table in TABLES:
            cur.execute("SELECT count(*) AS n FROM " + table)
            counts[table] = cur.fetchone()["n"]
    return counts, password


if __name__ == "__main__":
    counts, password = seed()
    print("Seed committed:", counts)
    print("Local fixture account password:", password)
    print("Use this password with client@example.com, freelancer@example.com or admin@example.com on /login.")







