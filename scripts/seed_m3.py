"""Populate a fresh M3 database atomically with fictional data and valid workflows."""

import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from app.members import suleyman, koray, baris
from app.services.acceptance import accept_in_transaction
from app.services.workflow import perform_action
from app.services.features import leave_review, moderate, task_change
from scripts.seed_demo import seed, TABLES


def seed_m3(dsn=None):
    with transaction(dsn) as cur:
        _, password = seed(cursor=cur)
        users = []
        names = [
            "Ada Kaya", "Bora Demir", "Ceren Deniz", "Derya Acar", "Efe Yildiz", "Elif Arslan", "Emre Cetin", "Eylul Aslan", "Ipek Aksoy",
            "Kaan Aydin", "Lale Yilmaz", "Mina Gunes", "Murat Tekin", "Nehir Yildirim", "Ozan Can", "Pelin Ozturk", "Rana Kurt",
            "Sarp Ergin", "Seda Akin", "Selim Uzun", "Simge Oz", "Tuna Yavuz", "Yagiz Toprak", "Zeynep Eren",
        ]
        for n, name in enumerate(names, 1):
            cur.execute(
                "INSERT INTO users(email,password_hash,display_name,biography) VALUES(%s,%s,%s,%s) RETURNING user_id",
                (f"member{n:02}@example.com", generate_password_hash(password), name, "Available for clearly scoped freelance projects."),
            )
            uid = cur.fetchone()["user_id"]
            users.append(uid)
            cur.execute(
                "INSERT INTO profile_entries(user_id,entry_type,label) VALUES(%s,'skill',%s)",
                (uid, ["Translation", "Editing", "Web design", "Data analysis"][n % 4]),
            )
            if n % 6 == 0:
                cur.execute(
                    "INSERT INTO profile_entries(user_id,entry_type,label,url) VALUES(%s,'portfolio','Selected work','https://example.com/portfolio')",
                    (uid,),
                )
