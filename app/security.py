import secrets
from functools import wraps
from flask import g, session, request, abort, redirect, url_for
from app.db import transaction


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def install_security(app):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def identity_and_csrf():
        g.user = None
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("_csrf")
            provided = request.form.get("_csrf", "")
            if not expected or not provided.isascii() or not secrets.compare_digest(expected, provided):
                abort(400, description="This form expired. Reload the page and try again.")
        if session.get("user_id"):
            with transaction() as cur:
                cur.execute(
                    "SELECT user_id,display_name,email,is_admin,account_status,biography FROM users WHERE user_id=%s", (session["user_id"],)
                )
                g.user = cur.fetchone()
            if not g.user or g.user["account_status"] != "active":
                suspended = g.user is not None
                session.clear()
                g.user = None
                if suspended:
                    abort(403, description="This account is suspended. Your session has ended.")

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
        )
        if g.get("user"):
            response.headers["Cache-Control"] = "no-store"
        return response


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            if request.method == "GET" and request.endpoint == "market.new_task":
                return redirect(url_for("auth.login", post=1))
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
