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
        cur.execute("""SELECT r.*,u.display_name AS target_name,t.title AS target_title FROM reports r
          LEFT JOIN users u ON u.user_id=r.target_user_id LEFT JOIN tasks t ON t.task_id=r.target_task_id
          WHERE r.status='resolved' ORDER BY r.report_id DESC""")
        resolved = cur.fetchall()
    return render_template("moderation.html", queue=queue, resolved=resolved)


@bp.post("/admin/reports/<int:report_id>")
@admin_required
def decision(report_id):
    with transaction() as cur:
        moderate(cur, g.user["user_id"], report_id, request.form.get("action"), request.form.get("reason"))
    flash("Decision recorded.")
    return redirect(url_for("community.admin_reports"))


#lines 95-116 are below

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