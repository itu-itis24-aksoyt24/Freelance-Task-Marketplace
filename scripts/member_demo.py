"""Run one assigned operation. Default ROLLBACK; --commit persists the change."""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from scripts.demo_refs import demo_users, sample_listing, sample_assignment
from app.members import taner, koray, suleyman, erdem, baris


class DemoRollback(Exception):
    pass


def perform(cur, member):
    users = demo_users(cur)
    actor = users["newcomer"]
    if member in ("koray", "baris"):
        task = sample_listing(cur, users["client"], for_write=True)
    if member == "taner":
        result = taner.update_profile(cur, actor, "Selin Aydin", "Available for translation and editing projects.")
        extra = taner.read_assignments(cur, users["client"])
    elif member == "koray":
        result = koray.create_proposal(cur, actor, task, "850.00", 3, "I will provide a proofread translation within three days.")
        extra = koray.read_history(cur, users["client"], sample_assignment(cur, users["client"]))
    elif member == "suleyman":
        extra = suleyman.read_categories(cur)
        result = suleyman.create_draft(
            cur, actor, extra[0]["category_id"], "Demo brief " + uuid4().hex[:6],
            "Analyze the anonymized survey and prepare a short summary.", 1200, datetime.now(timezone.utc) + timedelta(days=14),
        )
    elif member == "erdem":
        result = erdem.add_skill(cur, actor, "Proofreading " + uuid4().hex[:6])
        extra = erdem.read_reviews(cur, users["freelancer"])
    else:
        result = baris.create_report(cur, actor, "Please review the scope of this public listing.", target_task_id=task)
        extra = baris.read_own_decisions(cur, actor)
    print(json.dumps({"member": member, "write_result": dict(result), "read_result": [dict(r) for r in extra]}, default=str, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("member", choices=["taner", "koray", "suleyman", "erdem", "baris"])
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()
    try:
        with transaction() as cur:
            perform(cur, args.member)
            if not args.commit:
                raise DemoRollback()
        print("COMMITTED: change is stored in PostgreSQL.")
    except DemoRollback:
        print("ROLLED BACK: SQL executed; fixture data remains unchanged (identity counters may advance).")


if __name__ == "__main__":
    main()
