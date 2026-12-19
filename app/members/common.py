"""Shared validation for member services. HTTP callers obtain actor_id from session."""

from decimal import Decimal, InvalidOperation
import re
from app.services.acceptance import RuleViolation


def active(cur, actor_id, for_update=False):
    lock = " FOR UPDATE" if for_update else " FOR SHARE"
    cur.execute("SELECT * FROM users WHERE user_id=%s" + lock, (actor_id,))
    row = cur.fetchone()
    if not row or row["account_status"] != "active":
        raise RuleViolation("An active account is required.")
    return row


def text(value, name, maximum):
    if not isinstance(value, str) or "\x00" in value or not value.strip() or len(value.strip()) > maximum:
        raise RuleViolation(f"{name} must contain 1–{maximum} characters.")
    return value.strip()


def amount(value):
    try:
        raw = str(value).strip()
        if not re.fullmatch(r"[0-9]{1,10}(?:[.][0-9]{1,2})?", raw):
            raise ValueError()
        result = Decimal(raw)
        if result <= 0:
            raise ValueError()
        return result
    except (InvalidOperation, ValueError):
        raise RuleViolation("Amount must be positive with at most two decimal places.") from None