from flask import Blueprint, g, request, render_template, redirect, url_for, abort, flash
from app.db import transaction
from app.security import login_required
from app.members import suleyman, koray
from app.members.common import active, amount, text
from app.services.features import integer, deadline, task_change, proposal_change, leave_review
from app.services.acceptance import accept_proposal, RuleViolation
from app.services.workflow import change_assignment
from app.queries import run_query

bp = Blueprint("market", __name__)


@bp.get("/dashboard")
@login_required
def dashboard():
    with transaction() as cur:
        rows = run_query(cur, 4, g.user["user_id"])
    return render_template("dashboard.html", rows=rows)


@bp.route("/tasks/new", methods=["GET", "POST"])
@login_required
def new_task():
    return task_form()


def task_errors(cur, form, categories):
    """Collect all field errors before the first write."""
    errors = {}
    for field, label, limit in [("title", "Title", 160), ("description", "Brief", 10000)]:
        try:
            text(form.get(field), label, limit)
        except RuleViolation as exc:
            errors[field] = str(exc)
    if form.get("category_id") not in {str(c["category_id"]) for c in categories}:
        errors["category_id"] = "Choose an active category."
    try:
        amount(form.get("budget"))
    except RuleViolation:
        errors["budget"] = "Enter a positive budget with at most two decimal places."
    try:
        due = deadline(form.get("deadline"))
        cur.execute("SELECT clock_timestamp() AS now")
        if due <= cur.fetchone()["now"]:
            errors["deadline"] = "Choose a future deadline in UTC."
    except RuleViolation as exc:
        errors["deadline"] = str(exc)
    return errors


def task_form(task_id=None):
    uid = g.user["user_id"]
    errors = {}
    with transaction() as cur:
        task = visible_task(cur, task_id) if task_id is not None else None
        if task and task["owner_id"] != uid:
            abort(403)
        if task and task["status"] not in ("draft", "open"):
            raise RuleViolation("Only draft or open tasks can be edited.")
        categories = suleyman.read_categories(cur)
        # An already published task may keep its original, now inactive category.
        if task and task["status"] == "open" and not any(c["category_id"] == task["category_id"] for c in categories):
            categories.append({"category_id": task["category_id"], "name": task["category"] + " (current only)"})
        if request.method == "POST":
            form = request.form
            errors = task_errors(cur, form, categories)
            if not errors:
                if task:
                    task_change(cur, uid, task_id, "edit", form)
                else:
                    draft = suleyman.create_draft(
                        cur, uid, integer(form["category_id"]), form["title"], form["description"],
                        form["budget"], deadline(form["deadline"]),
                    )
                    task_id = draft["task_id"]
                    if form.get("publish") == "on":
                        task_change(cur, uid, task_id, "publish", {})
        elif task:
            form = dict(task, deadline=task["deadline"].strftime("%Y-%m-%dT%H:%M:%S"))
        else:
            form = {}
    if request.method == "POST" and not errors:
        flash("Task updated." if task else "Task saved.")
        return redirect(url_for("market.task_detail", task_id=task_id))
    return render_template("task_form.html", task=task, categories=categories, form=form, errors=errors), 400 if errors else 200


def visible_task(cur, task_id):
    cur.execute(
        """SELECT t.*,c.name AS category,u.display_name AS owner,
             (t.status='open' AND NOT t.is_hidden AND t.deadline>clock_timestamp()) AS taking_offers
      FROM tasks t
      JOIN categories c USING(category_id) JOIN users u ON u.user_id=t.owner_id WHERE task_id=%s""",
        (task_id,),
    )
    task = cur.fetchone()
    if not task:
        abort(404)
    uid = g.user["user_id"] if g.user else None
    if uid != task["owner_id"] and not (g.user and g.user["is_admin"]) and (task["published_at"] is None or task["is_hidden"]):
        abort(404)
    return task


@bp.get("/tasks/<int:task_id>")
def task_detail(task_id):
    with transaction() as cur:
        task = visible_task(cur, task_id)
        offers = []
        own = None
        assignment = None
        if g.user:
            uid = g.user["user_id"]
            if uid == task["owner_id"]:
                offers = run_query(cur, 1, uid, task_id=task_id)
            cur.execute("SELECT * FROM proposals WHERE task_id=%s AND freelancer_id=%s", (task_id, uid))
            own = cur.fetchone()
            cur.execute(
                """SELECT a.assignment_id FROM assignments a JOIN proposals p ON p.proposal_id=a.proposal_id
              WHERE a.task_id=%s AND (%s=%s OR p.freelancer_id=%s)""",
                (task_id, uid, task["owner_id"], uid),
            )
            assignment = cur.fetchone()
    return render_template("task_detail.html", task=task, offers=offers, own=own, assignment=assignment)


@bp.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    return task_form(task_id)


@bp.post("/tasks/<int:task_id>/<action>")
@login_required
def task_action(task_id, action):
    if action not in ("publish", "close", "delete"):
        abort(404)
    with transaction() as cur:
        task_change(cur, g.user["user_id"], task_id, action, {})
    flash("Task " + ("deleted" if action == "delete" else "updated") + ".")
    return redirect(url_for("market.dashboard") if action == "delete" else url_for("market.task_detail", task_id=task_id))


@bp.post("/tasks/<int:task_id>/proposals")
@login_required
def propose(task_id):
    with transaction() as cur:
        koray.create_proposal(
            cur, g.user["user_id"], task_id, request.form.get("price"), integer(request.form.get("days"), "Duration", 1, 3650),
            request.form.get("message"), task_version=request.form.get("task_version", ""),
        )
    flash("Proposal submitted.")
    return redirect(url_for("market.task_detail", task_id=task_id))


@bp.post("/proposals/<int:proposal_id>/<action>")
@login_required
def proposal_action(proposal_id, action):
    if action not in ("edit", "withdraw"):
        abort(404)
    with transaction() as cur:
        task_id = proposal_change(cur, g.user["user_id"], proposal_id, action, request.form)
    flash("Proposal updated.")
    if action == "withdraw":
        return redirect(url_for("market.dashboard"))
    return redirect(url_for("market.task_detail", task_id=task_id))


@bp.post("/tasks/<int:task_id>/accept/<int:proposal_id>")
@login_required
def accept(task_id, proposal_id):
    version = request.form.get("offer_version")
    if not version:
        abort(400, description="Reload the task to see the current proposal.")
    assignment_id = accept_proposal(g.user["user_id"], task_id, proposal_id, version=version)
    flash("Agreement created. Fund the simulated payment before work starts.")
    return redirect(url_for("market.assignment_detail", assignment_id=assignment_id))


@bp.get("/assignments/<int:assignment_id>")
@login_required
def assignment_detail(assignment_id):
    uid = g.user["user_id"]
    with transaction() as cur:
        active(cur, uid)
        cur.execute(
            """SELECT a.*,t.title,t.owner_id,p.freelancer_id,
          client.display_name AS client_name, worker.display_name AS worker_name,
          a.started_at+a.agreed_duration_days*interval '24 hours' AS due_at
          FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
          JOIN users client ON client.user_id=t.owner_id JOIN users worker ON worker.user_id=p.freelancer_id
          WHERE assignment_id=%s AND %s IN (t.owner_id,p.freelancer_id) FOR SHARE OF a""",
            (assignment_id, uid),
        )
        a = cur.fetchone()
        if not a:
            abort(404)
        summary = run_query(cur, 2, uid, assignment_id=assignment_id)[0]
        history = koray.read_history(cur, uid, assignment_id)
        cur.execute("SELECT reviewer_id,rating,review_text FROM reviews WHERE assignment_id=%s", (assignment_id,))
        reviews = cur.fetchall()
        cur.execute("SELECT max(event_id) AS id FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (assignment_id,))
        delivery_id = cur.fetchone()["id"]
    return render_template("assignment.html", a=a, summary=summary, history=history, reviews=reviews, delivery_id=delivery_id)


@bp.post("/assignments/<int:assignment_id>/<action>")
@login_required
def assignment_action(assignment_id, action):
    if action not in ("fund", "start", "deliver", "revise", "approve", "cancel"):
        abort(404)
    values = {}
    for key in ("note", "delivery_url"):
        if request.form.get(key, "").strip():
            values[key] = request.form[key]
    if request.form.get("delivery_id"):
        values["delivery_id"] = integer(request.form["delivery_id"])
    change_assignment(g.user["user_id"], assignment_id, action, **values)
    flash("Assignment updated. Payments are simulated; no real money moved.")
    return redirect(url_for("market.assignment_detail", assignment_id=assignment_id))


@bp.post("/assignments/<int:assignment_id>/review")
@login_required
def review(assignment_id):
    with transaction() as cur:
        leave_review(cur, g.user["user_id"], assignment_id, request.form.get("rating"), request.form.get("review_text"))
    flash("Review saved.")
    return redirect(url_for("market.assignment_detail", assignment_id=assignment_id))
