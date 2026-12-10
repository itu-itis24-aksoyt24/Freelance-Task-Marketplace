import re
from flask import Blueprint, request, render_template, redirect, url_for, session, g, flash
from werkzeug.security import generate_password_hash, check_password_hash
from app.db import transaction
from app.members.common import text
from app.services.acceptance import RuleViolation
from app.security import login_required

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = text(request.form.get("display_name"), "Name", 80)
        email = text(request.form.get("email"), "Email", 254).lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise RuleViolation("Enter a valid email address.")
        password = request.form.get("password", "")
        if not 10 <= len(password) <= 128 or "\x00" in password:
            raise RuleViolation("Use a password of 10–128 characters.")
        hashed = generate_password_hash(password, method="scrypt")
        with transaction() as cur:
            cur.execute(
                "INSERT INTO users(email,password_hash,display_name,is_admin) VALUES(%s,%s,%s,FALSE) RETURNING user_id",
                (email, hashed, name),
            )
            uid = cur.fetchone()["user_id"]
        session.clear()
        session["user_id"] = uid
        flash("Account created. You can post tasks and offer your skills.")
        return redirect(url_for("market.dashboard"))
    return render_template("auth.html", register=True)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(email) > 254 or "\x00" in email or len(password) > 128:
            raise RuleViolation("Invalid email or password.")
        with transaction() as cur:
            cur.execute("SELECT user_id,password_hash,account_status FROM users WHERE email=%s", (email,))
            user = cur.fetchone()
        try:
            valid = bool(user and check_password_hash(user["password_hash"], password))
        except (ValueError, TypeError):
            valid = False
        if not valid or user["account_status"] != "active":
            raise RuleViolation("Invalid credentials or account unavailable.")
        session.clear()
        session["user_id"] = user["user_id"]
        flash("Welcome back.")
        return redirect(url_for("market.dashboard"))
    return render_template("auth.html", register=False)


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("index"))
