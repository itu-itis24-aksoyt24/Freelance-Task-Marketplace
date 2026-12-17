import re

from flask import Blueprint, request, render_template, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from app.db import transaction
from app.security import login_required

bp = Blueprint("auth", __name__)


def sign_in(user_id):
    session.clear()
    session["user_id"] = user_id
    task = request.args.get("task", type=int)
    if task and 0 < task < 2**63:
        return redirect(url_for("market.task_detail", task_id=task))
    if request.args.get("post") == "1":
        return redirect(url_for("market.new_task"))
    return redirect(url_for("market.dashboard"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth.html", register=True, errors={})
    name = request.form.get("display_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    errors = {}
    if not 1 <= len(name) <= 80 or "\x00" in name:
        errors["display_name"] = "Enter a display name of 1–80 characters."
    if len(email) > 254 or "\x00" in email or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        errors["email"] = "Enter a valid email address."
    if not 10 <= len(password) <= 128 or "\x00" in password or not password.strip():
        errors["password"] = "Use a password of 10–128 characters."
    if errors:
        return render_template("auth.html", register=True, errors=errors), 400

    hashed = generate_password_hash(password, method="scrypt")
    with transaction() as cur:
        cur.execute(
            """INSERT INTO users(email,password_hash,display_name) VALUES(%s,%s,%s)
               ON CONFLICT (email) DO NOTHING RETURNING user_id""",
            (email, hashed, name),
        )
        account = cur.fetchone()
    if not account:
        errors["email"] = "That email is already registered. Sign in or choose another address."
        return render_template("auth.html", register=True, errors=errors), 409
    response = sign_in(account["user_id"])
    flash("Account created. You can post tasks and offer your skills.")
    return response


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth.html", register=False, errors={})
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = None
    if 0 < len(email) <= 254 and "\x00" not in email and 0 < len(password) <= 128:
        with transaction() as cur:
            cur.execute("SELECT user_id,password_hash,account_status FROM users WHERE email=%s", (email,))
            user = cur.fetchone()
    try:
        valid = bool(user and check_password_hash(user["password_hash"], password))
    except (ValueError, TypeError):
        valid = False
    if not valid or user["account_status"] != "active":
        errors = {"password": "Invalid credentials or account unavailable."}
        return render_template("auth.html", register=False, errors=errors), 400
    response = sign_in(user["user_id"])
    flash("Welcome back.")
    return response


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("index"))
