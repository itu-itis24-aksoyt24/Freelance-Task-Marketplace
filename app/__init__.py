import os, secrets
from datetime import datetime, timezone
from flask import Flask, render_template, request, abort
from psycopg2 import Error, IntegrityError
from werkzeug.exceptions import HTTPException
from app.db import transaction
from app.services.acceptance import RuleViolation
from app.services.features import integer
from app.members.common import amount
from app.queries import search_tasks


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1", MAX_CONTENT_LENGTH=256 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    from app.security import install_security

    install_security(app)
    from app.routes.auth import bp as auth
    from app.routes.market import bp as market
    from app.routes.community import bp as community

    for bp in (auth, market, community):
        app.register_blueprint(bp)

    @app.errorhandler(RuleViolation)
    def invalid(error):
        return render_template("error.html", message=str(error)), 400

    @app.errorhandler(IntegrityError)
    def conflict(error):
        return (
            render_template(
                "error.html", message="This conflicts with existing data. Check for a duplicate entry or a record still used elsewhere."
            ), 409,
        )

    @app.errorhandler(Error)
    def database_error(error):
        return render_template("error.html", message="The database is temporarily unavailable. Please try again."), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return render_template("error.html", message=error.description), error.code

    @app.template_filter("money")
    def money(value):
        precision = 0 if value == int(value) else 2
        return f"{value:,.{precision}f} TRY"

    @app.template_filter("stamp")
    def stamp(value):
        return value.strftime("%d %b %Y, %H:%M UTC")

    @app.template_filter("age")
    def age(value):
        minutes = int((datetime.now(timezone.utc) - value).total_seconds() // 60)
        if minutes < 1:
            return "Just now"
        if minutes < 60:
            return f"{minutes}m ago"
        if minutes < 1440:
            return f"{minutes // 60}h ago"
        return f"{minutes // 1440}d ago"

    @app.get("/")
    def index():
        try:
            with transaction() as cur:
                recent, _ = search_tasks(cur, "%", 1)
        except Error:
            return render_template("index.html", recent=[], unavailable=True)
        return render_template("index.html", recent=recent[:6])

    @app.get("/health/db")
    def db_health():
        try:
            with transaction() as cur:
                cur.execute("SELECT 1 AS ok")
                cur.fetchone()
            return {"database": "connected"}
        except (Error, KeyError):
            return {"database": "unavailable"}, 503

    @app.get("/tasks")
    def tasks():
        q = request.args.get("q", "").strip()[:160]
        if "\x00" in q:
            abort(400, description="Invalid search text.")
        try:
            page = max(1, int(request.args.get("page", "1")))
        except ValueError:
            page = 1
        if page > 1_000_000:
            abort(400, description="Page number is too large.")
        category = integer(request.args["category"]) if request.args.get("category") else None
        minimum = amount(request.args["minimum"]) if request.args.get("minimum") else None
        maximum = amount(request.args["maximum"]) if request.args.get("maximum") else None
        if minimum is not None and maximum is not None and minimum > maximum:
            raise RuleViolation("Minimum budget must not exceed maximum.")
        sort = request.args.get("sort", "newest")
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        try:
            with transaction() as cur:
                rows, total = search_tasks(cur, pattern, page, category, minimum, maximum, sort)
                cur.execute("SELECT category_id,name FROM categories ORDER BY name")
                categories = cur.fetchall()
            args = {k: request.args[k] for k in ("q", "category", "minimum", "maximum", "sort") if request.args.get(k)}
            return render_template(
                "tasks.html", tasks=rows, q=q, page=page, total=total, pages=max(1, (total + 19) // 20), categories=categories, args=args
            )
        except (Error, KeyError):
            return render_template("error.html", message="We could not load the tasks. Please try again."), 503

    return app
