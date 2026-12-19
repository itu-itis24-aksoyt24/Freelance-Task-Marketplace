from flask import Blueprint, g, request, render_template, redirect, url_for, abort, flash
from app.db import transaction
from app.security import login_required, admin_required
from app.members import taner, erdem, baris
from app.services.features import entry_change, integer, category_change, moderate
from app.queries import run_query

bp = Blueprint("community", __name__)


@bp.get("/profiles/<int:user_id>")
def profile(user_id):
    with transaction() as cur:
        cur.execute("SELECT user_id,display_name,biography FROM users WHERE user_id=%s", (user_id,))
        person = cur.fetchone()
        if not person:
            abort(404)
        cur.execute("SELECT * FROM profile_entries WHERE user_id=%s ORDER BY entry_id", (user_id,))
        entries = cur.fetchall()
        reviews = erdem.read_reviews(cur, user_id)
        cur.execute("SELECT AVG(rating) AS average,COUNT(*) AS count FROM reviews WHERE reviewee_id=%s", (user_id,))
        rating = cur.fetchone()
    return render_template("profile.html", person=person, entries=entries, reviews=reviews, rating=rating)


@bp.post("/profile")
@login_required
def update_profile():
    with transaction() as cur:
        taner.update_profile(cur, g.user["user_id"], request.form.get("display_name"), request.form.get("biography", ""))
    flash("Profile updated.")
    return redirect(url_for("community.profile", user_id=g.user["user_id"]))


@bp.post("/profile/entries")
@login_required
def add_entry():
    with transaction() as cur:
        entry_change(cur, g.user["user_id"], "create", request.form)
    return redirect(url_for("community.profile", user_id=g.user["user_id"]))


@bp.post("/profile/entries/<int:entry_id>/<action>")
@login_required
def change_entry(entry_id, action):
    if action not in ("edit", "delete"):
        abort(404)
    with transaction() as cur:
        entry_change(cur, g.user["user_id"], action, request.form, entry_id)
    return redirect(url_for("community.profile", user_id=g.user["user_id"]))


@bp.route("/reports", methods=["GET", "POST"])
@login_required
def reports():
    uid = g.user["user_id"]
    with transaction() as cur:
        if request.method == "POST":
            kind = request.form.get("target_type")
            target = integer(request.form.get("target_id"))
            if kind not in ("task", "user"):
                abort(400)
            baris.create_report(
                cur, uid, request.form.get("reason"), target_task_id=target if kind == "task" else None,
                target_user_id=target if kind == "user" else None,
            )
        rows = run_query(cur, 6, uid)
    if request.method == "POST":
        flash("Report submitted.")
        return redirect(url_for("community.reports"))
    return render_template("reports.html", rows=rows)


@bp.get("/admin/reports")
@admin_required
def admin_reports():
    with transaction() as cur:
        queue = run_query(cur, 5, g.user["user_id"])
        cur.execute(
            """SELECT r.report_id,r.reason,r.target_task_id,r.target_user_id,
                      u.display_name AS target_name,t.title AS target_title,
                      h.action_type,h.created_at,h.reason AS decision_reason,admin.display_name AS moderator,
                      h.old_state,h.new_state,
                      row_number() OVER (PARTITION BY r.report_id ORDER BY h.action_id DESC) AS position
               FROM reports r JOIN moderation_history h USING(report_id)
               JOIN users admin ON admin.user_id=h.admin_id
               LEFT JOIN users u ON u.user_id=r.target_user_id LEFT JOIN tasks t ON t.task_id=r.target_task_id
               WHERE r.status='resolved' ORDER BY h.action_id DESC"""
        )
        resolved = cur.fetchall()
    return render_template("moderation.html", queue=queue, resolved=resolved)


@bp.post("/admin/reports/<int:report_id>")
@admin_required
def decision(report_id):
    with transaction() as cur:
        moderate(cur, g.user["user_id"], report_id, request.form.get("action"), request.form.get("reason"))
    flash("Decision recorded.")
    return redirect(url_for("community.admin_reports"))


@bp.route("/admin/categories", methods=["GET", "POST"])
@admin_required
def categories():
    with transaction() as cur:
        if request.method == "POST":
            category_change(cur, g.user["user_id"], "create", request.form)
        cur.execute("SELECT * FROM categories ORDER BY category_id")
        rows = cur.fetchall()
    if request.method == "POST":
        return redirect(url_for("community.categories"))
    return render_template("categories.html", rows=rows)


@bp.post("/admin/categories/<int:category_id>/<action>")
@admin_required
def category_action(category_id, action):
    if action not in ("edit", "delete"):
        abort(404)
    with transaction() as cur:
        category_change(cur, g.user["user_id"], action, request.form, category_id)
    flash("Category updated.")
    return redirect(url_for("community.categories"))
