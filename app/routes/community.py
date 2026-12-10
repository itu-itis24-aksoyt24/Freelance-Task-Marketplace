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