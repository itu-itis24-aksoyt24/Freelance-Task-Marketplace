"""Run a complete simulated agreement in one transaction; roll back by default."""

import argparse
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from app.services.acceptance import accept_in_transaction
from app.services.workflow import perform_action
from app.members.suleyman import create_draft
from app.services.features import task_change
from datetime import datetime, timezone, timedelta


class DemoRollback(Exception):
    pass


def run(cur, scenario):
    cur.execute("SELECT user_id,email FROM users WHERE email IN ('client@example.com','freelancer@example.com')")
    users = {row["email"].split("@")[0]: row["user_id"] for row in cur.fetchall()}
    if len(users) != 2:
        raise ValueError("Run seed_m4.py on a fresh M4 database first.")
    client, worker = users["client"], users["freelancer"]
    cur.execute("SELECT category_id FROM categories WHERE is_active ORDER BY category_id LIMIT 1")
    category = cur.fetchone()["category_id"]
    draft = create_draft(cur, client, category, "Workflow demo " + uuid4().hex[:8],
                         "Disposable workflow example", 1000, datetime.now(timezone.utc) + timedelta(days=7))
    task = draft["task_id"]
    task_change(cur, client, task, "publish", {})
    cur.execute(
        """INSERT INTO proposals(task_id,freelancer_id,proposed_amount,estimated_days,message)
        VALUES(%s,%s,900,3,'Deliver within three days of starting.') RETURNING proposal_id""", (task, worker),
    )
    proposal = cur.fetchone()["proposal_id"]
    assignment = accept_in_transaction(cur, client, task, proposal)
    print(f"Created assignment {assignment}: accepted / pending; agreed amount 900.00 TRY")

    def act(actor, action, **values):
        result = perform_action(cur, actor, assignment, action, **values)
        print(f"{action}: {result['status']} / {result['payment_status']}")

    def latest_delivery():
        cur.execute("SELECT max(event_id) AS id FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (assignment,))
        return cur.fetchone()["id"]

    if scenario == "cancel-unfunded":
        act(client, "cancel")
    else:
        act(client, "fund")
        if scenario == "refund":
            act(client, "cancel")
        else:
            act(worker, "start")
            act(worker, "deliver", note="First translation delivered.")
            act(client, "revise", delivery_id=latest_delivery(), note="Please correct the final heading.")
            act(worker, "deliver", delivery_url="https://example.com/final-translation")
            act(client, "approve", delivery_id=latest_delivery())
    cur.execute(
        "SELECT event_type,actor_id,old_state,new_state FROM assignment_history WHERE assignment_id=%s ORDER BY event_id", (assignment,)
    )
    for event in cur.fetchall():
        print(dict(event))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=["complete", "refund", "cancel-unfunded"])
    parser.add_argument("--commit", action="store_true", help="Persist the newly created demo records.")
    args = parser.parse_args()
    try:
        with transaction() as cur:
            run(cur, args.scenario)
            if not args.commit:
                raise DemoRollback()
        print("COMMITTED: fictional demonstration records stored; no actual money moved.")
    except DemoRollback:
        print("ROLLED BACK: no demo rows kept; identity counters may advance. No actual money moved.")


if __name__ == "__main__":
    main()
