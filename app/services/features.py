"""Raw SQL mutations for marketplace forms. Call inside transaction(); never swallow errors."""

from datetime import datetime, timezone
from urllib.parse import urlsplit
from app.members.common import active, text, amount
from app.services.acceptance import RuleViolation


def integer(value, label="Identifier", minimum=1, maximum=9223372036854775807):
    try:
        if isinstance(value, bool):
            raise ValueError()
        raw = str(value)
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError()
        result = int(raw)
        if not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise RuleViolation(f"{label} must be between {minimum} and {maximum}.") from None


def deadline(value):
    try:
        if not isinstance(value, str) or "T" not in value:
            raise ValueError()
        result = datetime.fromisoformat(value)
        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)
        return result.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        raise RuleViolation("Enter a valid deadline (UTC).") from None


def task_change(cur, actor, task_id, action, values):
    active(cur, actor)
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (task_id,))
    task = cur.fetchone()
    if not task or task["owner_id"] != actor:
        raise RuleViolation("Only the task owner can change it.")
    cur.execute("SELECT 1 FROM assignments WHERE task_id=%s", (task_id,))
    if cur.fetchone():
        raise RuleViolation("Accepted task terms cannot be changed.")
    if action == "delete":
        if task["status"] != "draft":
            raise RuleViolation("Only unused draft tasks can be deleted.")
        cur.execute("DELETE FROM tasks WHERE task_id=%s", (task_id,))
        return
    if action == "close":
        if task["status"] not in ("draft", "open"):
            raise RuleViolation("Task is already closed.")
        cur.execute("UPDATE proposals SET status='rejected',updated_at=clock_timestamp() WHERE task_id=%s AND status='pending'", (task_id,))
        cur.execute("UPDATE tasks SET status='closed',updated_at=clock_timestamp() WHERE task_id=%s", (task_id,))
        return
    if task["status"] not in ("draft", "open"):
        raise RuleViolation("Closed tasks cannot be reopened or edited.")
    if action == "edit":
        # The task lock also serializes this check with new offers and withdrawals.
        cur.execute("SELECT 1 FROM proposals WHERE task_id=%s AND status='pending' LIMIT 1", (task_id,))
        if cur.fetchone():
            raise RuleViolation("This brief has pending offers. Close it and post a new task to change the terms.")
        category = integer(values.get("category_id"))
        due = deadline(values.get("deadline"))
        cur.execute("SELECT is_active FROM categories WHERE category_id=%s FOR SHARE", (category,))
        cat = cur.fetchone()
        cur.execute("SELECT clock_timestamp() AS now")
        now = cur.fetchone()["now"]
        keep_existing = task["status"] == "open" and task["category_id"] == category
        if not cat or (not cat["is_active"] and not keep_existing) or due <= now:
            raise RuleViolation("Choose an active category and a future deadline.")
        cur.execute(
            """UPDATE tasks SET category_id=%s,title=%s,description=%s,budget=%s,deadline=%s,
          updated_at=clock_timestamp() WHERE task_id=%s""",
            (
                category, text(values.get("title"), "Title", 160), text(values.get("description"), "Description", 10000),
                amount(values.get("budget")), due, task_id,
            ),
        )
    elif action == "publish":
        cur.execute("SELECT is_active FROM categories WHERE category_id=%s FOR SHARE", (task["category_id"],))
        cat = cur.fetchone()
        cur.execute("SELECT clock_timestamp() AS now")
        now = cur.fetchone()["now"]
        if task["status"] != "draft" or task["is_hidden"] or not cat["is_active"] or task["deadline"] <= now:
            raise RuleViolation("A visible draft with an active category and future deadline is required.")
        cur.execute(
            "UPDATE tasks SET status='open',published_at=clock_timestamp(),updated_at=clock_timestamp() WHERE task_id=%s", (task_id,)
        )
    else:
        raise RuleViolation("Unknown task action.")


def proposal_change(cur, actor, proposal_id, action, values):
    active(cur, actor)
    cur.execute("SELECT task_id FROM proposals WHERE proposal_id=%s", (proposal_id,))
    ref = cur.fetchone()
    if not ref:
        raise RuleViolation("Proposal not found.")
    cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (ref["task_id"],))
    task = cur.fetchone()
    cur.execute("SELECT * FROM proposals WHERE proposal_id=%s FOR UPDATE", (proposal_id,))
    proposal = cur.fetchone()
    if proposal["freelancer_id"] != actor or proposal["status"] != "pending":
        raise RuleViolation("Only your pending proposal can be changed.")
    if action == "withdraw":
        cur.execute("UPDATE proposals SET status='withdrawn',updated_at=clock_timestamp() WHERE proposal_id=%s", (proposal_id,))
    elif action == "edit":
        cur.execute("SELECT clock_timestamp() AS now")
        if task["status"] != "open" or task["is_hidden"] or task["deadline"] <= cur.fetchone()["now"]:
            raise RuleViolation("Task is unavailable.")
        cur.execute(
            """UPDATE proposals SET proposed_amount=%s,estimated_days=%s,message=%s,updated_at=clock_timestamp()
          WHERE proposal_id=%s""",
            (
                amount(values.get("price")), integer(values.get("days"), "Duration", 1, 3650), text(values.get("message"), "Message", 5000),
                proposal_id,
            ),
        )
    else:
        raise RuleViolation("Unknown proposal action.")
    return task["task_id"]


def entry_change(cur, actor, action, values, entry_id=None):
    active(cur, actor)
    if entry_id is not None:
        cur.execute("SELECT user_id FROM profile_entries WHERE entry_id=%s FOR UPDATE", (entry_id,))
        row = cur.fetchone()
        if not row or row["user_id"] != actor:
            raise RuleViolation("You can change only your own profile entries.")
    if action == "delete":
        cur.execute("DELETE FROM profile_entries WHERE entry_id=%s", (entry_id,))
        return
    kind = values.get("entry_type")
    label = text(values.get("label"), "Label", 120)
    url = None
    if kind == "portfolio":
        url = text(values.get("url"), "Portfolio URL", 2048)
        try:
            parsed = urlsplit(url)
            parsed.port
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url)
            ):
                raise ValueError()
        except ValueError:
            raise RuleViolation("Use a valid HTTP(S) portfolio URL.") from None
    elif kind != "skill":
        raise RuleViolation("Choose skill or portfolio.")
    if entry_id is None:
        cur.execute("INSERT INTO profile_entries(user_id,entry_type,label,url) VALUES(%s,%s,%s,%s)", (actor, kind, label, url))
    else:
        cur.execute("UPDATE profile_entries SET entry_type=%s,label=%s,url=%s WHERE entry_id=%s", (kind, label, url, entry_id))


def leave_review(cur, actor, assignment_id, rating, review):
    active(cur, actor)
    cur.execute(
        """SELECT a.status,t.owner_id,p.freelancer_id FROM assignments a JOIN tasks t USING(task_id)
       JOIN proposals p ON p.proposal_id=a.proposal_id WHERE assignment_id=%s FOR SHARE OF a""",
        (assignment_id,),
    )
    a = cur.fetchone()
    if not a or a["status"] != "completed" or actor not in (a["owner_id"], a["freelancer_id"]):
        raise RuleViolation("Only participants can review completed work.")
    other = a["freelancer_id"] if actor == a["owner_id"] else a["owner_id"]
    cur.execute(
        "INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,%s,%s)",
        (assignment_id, actor, other, integer(rating, "Rating", 1, 5), text(review, "Review", 5000)),
    )


def category_change(cur, actor, action, values, category_id=None):
    user = active(cur, actor)
    if not user["is_admin"]:
        raise RuleViolation("Administrator access required.")
    if action == "create":
        cur.execute("INSERT INTO categories(name) VALUES(%s)", (text(values.get("name"), "Category", 80),))
        return
    cur.execute("SELECT * FROM categories WHERE category_id=%s FOR UPDATE", (category_id,))
    cat = cur.fetchone()
    if not cat:
        raise RuleViolation("Category not found.")
    if action == "delete":
        cur.execute("DELETE FROM categories WHERE category_id=%s", (category_id,))
    elif action == "edit":
        cur.execute(
            "UPDATE categories SET name=%s,is_active=%s WHERE category_id=%s",
            (text(values.get("name"), "Category", 80), values.get("is_active") == "on", category_id),
        )
    else:
        raise RuleViolation("Unknown category action.")


def moderate(cur, actor, report_id, action, reason):
    reason = text(reason, "Decision reason", 5000)
    cur.execute("SELECT * FROM reports WHERE report_id=%s", (report_id,))
    ref = cur.fetchone()
    if not ref:
        raise RuleViolation("Report not found.")
    # Lock users in sorted order before any task/report, matching acceptance.
    ids = sorted({actor} | ({ref["target_user_id"]} if ref["target_user_id"] else set()))
    users = {}
    for uid in ids:
        cur.execute("SELECT * FROM users WHERE user_id=%s FOR UPDATE", (uid,))
        users[uid] = cur.fetchone()
    admin = users[actor]
    if not admin or not admin["is_admin"] or admin["account_status"] != "active":
        raise RuleViolation("Active administrator required.")
    target = None
    if ref["target_task_id"]:
        cur.execute("SELECT * FROM tasks WHERE task_id=%s FOR UPDATE", (ref["target_task_id"],))
        target = cur.fetchone()
    cur.execute("SELECT * FROM reports WHERE report_id=%s FOR UPDATE", (report_id,))
    report = cur.fetchone()
    # Only the report that imposed a sanction can reverse it.
    if action in ("restore", "reactivate"):
        cur.execute(
            "SELECT action_type FROM moderation_actions WHERE report_id=%s ORDER BY action_id DESC LIMIT 1",
            (report_id,),
        )
        last = cur.fetchone()
        required = "hide" if action == "restore" else "suspend"
        if report["status"] != "resolved" or not last or last["action_type"] != required:
            raise RuleViolation("Use the report that recorded the original decision.")
    elif report["status"] != "open":
        raise RuleViolation("This report is already resolved.")
    if action in ("hide", "restore"):
        if target is None:
            raise RuleViolation("This is not a task report.")
        hidden = action == "hide"
        if target["is_hidden"] == hidden:
            raise RuleViolation("The task is already in that state.")
        cur.execute("UPDATE tasks SET is_hidden=%s,updated_at=clock_timestamp() WHERE task_id=%s", (hidden, target["task_id"]))
    elif action in ("suspend", "reactivate"):
        if ref["target_user_id"] is None:
            raise RuleViolation("This is not an account report.")
        user = users[ref["target_user_id"]]
        new = "suspended" if action == "suspend" else "active"
        if user["is_admin"] or user["account_status"] == new:
            raise RuleViolation("Administrator accounts cannot be suspended here, and the account must change state.")
        cur.execute("UPDATE users SET account_status=%s WHERE user_id=%s", (new, user["user_id"]))
    elif action != "dismiss":
        raise RuleViolation("Unknown moderation action.")
    cur.execute(
        """INSERT INTO moderation_actions(report_id,admin_id,action_type,reason)
      VALUES(%s,%s,%s,%s)""",
        (report_id, actor, action, reason),
    )
    cur.execute("UPDATE reports SET status='resolved' WHERE report_id=%s", (report_id,))
