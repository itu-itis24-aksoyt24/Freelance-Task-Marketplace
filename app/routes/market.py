
#Lines 128 through 182 are below.
@bp.post("/tasks/<int:task_id>/accept/<int:proposal_id>")
@login_required
def accept(task_id, proposal_id):
    assignment_id = accept_proposal(g.user["user_id"], task_id, proposal_id)
    flash("Agreement created. Fund the simulated payment before work starts.")
    return redirect(url_for("market.assignment_detail", assignment_id=assignment_id))


@bp.get("/assignments/<int:assignment_id>")
@login_required
def assignment_detail(assignment_id):
    uid = g.user["user_id"]
    with transaction() as cur:
        cur.execute(
            """SELECT a.*,t.title,t.owner_id,p.freelancer_id,
          a.started_at+a.agreed_duration_days*interval '24 hours' AS due_at
          FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
          WHERE assignment_id=%s AND %s IN (t.owner_id,p.freelancer_id)""",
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
