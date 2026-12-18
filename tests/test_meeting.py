"""Additional database tests for the meeting operations and query privacy."""

import os, unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import psycopg2
from app.db import transaction
from app.members import taner, koray, suleyman, erdem, baris
from app.services.acceptance import accept_proposal, RuleViolation
from app.queries import run_query
import test_integration as fixtures


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL to run PostgreSQL tests")
class MeetingTests(unittest.TestCase):
    setUp = fixtures.DatabaseTests.setUp
    tearDown = fixtures.DatabaseTests.tearDown
    scalar = fixtures.DatabaseTests.scalar
    offer = fixtures.DatabaseTests.offer

    def test_five_member_writes_persist(self):
        with transaction(self.dsn) as cur:
            taner.update_profile(cur, self.worker, "Updated Worker", "Biography")
            task = suleyman.create_draft(
                cur, self.client, self.cat, "New brief", "Description", 100, datetime.now(timezone.utc) + timedelta(days=3)
            )
            cur.execute("UPDATE tasks SET status='open',published_at=clock_timestamp() WHERE task_id=%s", (task["task_id"],))
            p = koray.create_proposal(cur, self.worker, task["task_id"], 90, 2, "Offer")
            skill = erdem.add_skill(cur, self.worker, "Editing")
            report = baris.create_report(cur, self.worker, "Clarify scope", target_task_id=task["task_id"])
        self.assertEqual(self.scalar("SELECT display_name FROM users WHERE user_id=%s", (self.worker,)), "Updated Worker")
        self.assertEqual(self.scalar("SELECT status FROM proposals WHERE proposal_id=%s", (p["proposal_id"],)), "pending")
        self.assertEqual(self.scalar("SELECT label FROM profile_entries WHERE entry_id=%s", (skill["entry_id"],)), "Editing")
        self.assertEqual(self.scalar("SELECT reporter_id FROM reports WHERE report_id=%s", (report["report_id"],)), self.worker)

    def test_duplicate_offer_and_self_bid_rejected(self):
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                koray.create_proposal(cur, self.worker, self.task, 90, 2, "Duplicate")
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                koray.create_proposal(cur, self.client, self.task, 90, 2, "Self bid")

    def test_expired_hidden_closed_tasks_reject_bids(self):
        new = self.scalar("INSERT INTO users(email,password_hash,display_name) VALUES('new@example.com','test','New') RETURNING user_id")
        for change in ["is_hidden=TRUE", "is_hidden=FALSE,status='closed'"]:
            self.scalar("UPDATE tasks SET " + change + " WHERE task_id=%s", (self.task,))
            with self.assertRaises(RuleViolation):
                with transaction(self.dsn) as cur:
                    koray.create_proposal(cur, new, self.task, 50, 1, "Offer")
        # A separately created historical row allows expiry while respecting immutable created_at.
        expired = self.scalar(
            """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,created_at,published_at)
             VALUES(%s,%s,'Expired','Brief',100,clock_timestamp()-interval '1 day','open',clock_timestamp()-interval '3 days',clock_timestamp()-interval '2 days') RETURNING task_id""",
            (self.client, self.cat),
        )
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                koray.create_proposal(cur, new, expired, 50, 1, "Offer")

    def test_input_validation_and_inactive_category(self):
        for price in ["NaN", "Infinity", "-1", "1.001"]:
            with self.assertRaises(RuleViolation):
                with transaction(self.dsn) as cur:
                    suleyman.create_draft(cur, self.client, self.cat, "T", "D", price, datetime.now(timezone.utc) + timedelta(days=1))
        self.scalar("UPDATE categories SET is_active=FALSE WHERE category_id=%s", (self.cat,))
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                suleyman.create_draft(cur, self.client, self.cat, "T", "D", 10, datetime.now(timezone.utc) + timedelta(days=1))

    def test_suspended_member_cannot_write(self):
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.worker,))
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                erdem.add_skill(cur, self.worker, "Editing")

    def test_duplicate_skill_case_insensitive(self):
        with transaction(self.dsn) as cur:
            erdem.add_skill(cur, self.worker, "Editing")
        with self.assertRaises(psycopg2.IntegrityError):
            with transaction(self.dsn) as cur:
                erdem.add_skill(cur, self.worker, "editing")

    def test_multistep_rollback(self):
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                taner.update_profile(cur, self.worker, "Must roll back", "Bio")
                baris.create_report(cur, self.worker, "Missing target")
        self.assertEqual(self.scalar("SELECT display_name FROM users WHERE user_id=%s", (self.worker,)), "Worker")

    def test_dashboard_does_not_assign_rejected_bidder(self):
        a = accept_proposal(self.client, self.task, self.p1, self.dsn)
        with transaction(self.dsn) as cur:
            rows = run_query(cur, 4, self.other)
            self.assertEqual(len(rows), 1)
            self.assertIsNone(rows[0]["assignment_id"])
            self.assertEqual(koray.read_history(cur, self.other, a), [])
            self.assertEqual(taner.read_assignments(cur, self.other), [])
            self.assertEqual(run_query(cur, 2, self.other, assignment_id=a), [])

    def test_private_queries_and_admin_gate(self):
        with transaction(self.dsn) as cur:
            self.assertEqual(run_query(cur, 1, self.worker, task_id=self.task), [])
            report = baris.create_report(cur, self.worker, "Scope issue", target_task_id=self.task)
            self.assertEqual(run_query(cur, 6, self.other), [])
            self.assertEqual(run_query(cur, 6, self.worker)[0]["report_id"], report["report_id"])
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                run_query(cur, 5, self.worker)
        self.scalar("UPDATE users SET is_admin=TRUE WHERE user_id=%s", (self.client,))
        with transaction(self.dsn) as cur:
            self.assertEqual(len(run_query(cur, 5, self.client)), 1)

    def test_complex_search_and_proposal_rows(self):
        with transaction(self.dsn) as cur:
            rows = run_query(cur, 1, self.client, task_id=self.task)
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(r["review_count"] == 0 for r in rows))
            self.assertEqual(run_query(cur, 3, self.client, minimum=Decimal("101")), [])
            self.assertEqual(len(run_query(cur, 3, self.client, pattern="%Task%", category_id=self.cat)), 1)
