"""Run only with TEST_DATABASE_URL pointing to an EMPTY disposable PostgreSQL DB.
The suite rolls back its fixture DDL and data by dropping ONLY its private schema.
"""

import os
import unittest
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import make_dsn
from app import create_app
from app.services.acceptance import accept_proposal, RuleViolation


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL to run real PostgreSQL tests")
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.base = os.environ["TEST_DATABASE_URL"]
        self.schema = "qc_test_" + uuid.uuid4().hex
        with psycopg2.connect(self.base) as c:
            with c.cursor() as q:
                q.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.dsn = make_dsn(self.base, options="-c search_path=" + self.schema + ",public")
        c = psycopg2.connect(self.dsn)
        c.autocommit = True
        with c.cursor() as q:
            for f in ["001_schema.sql", "002_history_and_guards.sql"]:
                q.execute((Path(__file__).resolve().parents[1] / "sql" / f).read_text())
        c.close()
        self.client = self.scalar(
            "INSERT INTO users(email,password_hash,display_name) VALUES('c@example.com','test-only','Client') RETURNING user_id"
        )
        self.worker = self.scalar(
            "INSERT INTO users(email,password_hash,display_name) VALUES('w@example.com','test-only','Worker') RETURNING user_id"
        )
        self.other = self.scalar(
            "INSERT INTO users(email,password_hash,display_name) VALUES('o@example.com','test-only','Other') RETURNING user_id"
        )
        self.cat = self.scalar("INSERT INTO categories(name) VALUES('Translation') RETURNING category_id")
        self.task = self.scalar(
            "INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,published_at) VALUES(%s,%s,'Task','Description',100,clock_timestamp()+interval '7 days','open',clock_timestamp()) RETURNING task_id",
            (self.client, self.cat),
        )
        self.p1 = self.offer(self.worker)
        self.p2 = self.offer(self.other)

    def tearDown(self):
        with psycopg2.connect(self.base) as c:
            with c.cursor() as q:
                q.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema)))

    def scalar(self, query, params=()):
        with psycopg2.connect(self.dsn) as c:
            with c.cursor() as q:
                q.execute(query, params)
                return q.fetchone()[0] if q.description else None

    def offer(self, user):
        return self.scalar(
            "INSERT INTO proposals(task_id,freelancer_id,proposed_amount,message,estimated_days) VALUES(%s,%s,90,'Offer',2) RETURNING proposal_id",
            (self.task, user),
        )

    def test_acceptance_and_stored_history(self):
        a = accept_proposal(self.client, self.task, self.p1, self.dsn)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_history WHERE assignment_id=%s AND actor_id=%s", (a, self.client)), 2)
        self.assertEqual(self.scalar("SELECT status FROM proposals WHERE proposal_id=%s", (self.p2,)), "rejected")
        self.assertEqual(
            self.scalar("SELECT new_state FROM assignment_history WHERE assignment_id=%s AND event_type='payment_created'", (a,)), "pending"
        )

    def test_competing_acceptance(self):
        def run(p):
            try:
                accept_proposal(self.client, self.task, p, self.dsn)
                return True
            except RuleViolation:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [self.p1, self.p2]))
        self.assertEqual(sum(results), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events"), 2)

    def test_duplicate_proposal_and_bad_price(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.offer(self.worker)
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("UPDATE tasks SET budget=-1 WHERE task_id=%s", (self.task,))

    def test_report_exclusive_target(self):
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("INSERT INTO reports(reporter_id,reason) VALUES(%s,'Reason')", (self.client,))
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar(
                "INSERT INTO reports(reporter_id,target_user_id,target_task_id,reason) VALUES(%s,%s,%s,'Reason')",
                (self.client, self.worker, self.task),
            )

    def test_draft_can_close_without_publication(self):
        t = self.scalar(
            "INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline) VALUES(%s,%s,'Draft','Description',10,clock_timestamp()+interval '7 days') RETURNING task_id",
            (self.client, self.cat),
        )
        self.scalar("UPDATE tasks SET status='closed' WHERE task_id=%s", (t,))
        self.assertIsNone(self.scalar("SELECT published_at FROM tasks WHERE task_id=%s", (t,)))

    def test_suspended_and_wrong_owner(self):
        with self.assertRaises(RuleViolation):
            accept_proposal(self.worker, self.task, self.p1, self.dsn)
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.client,))
        with self.assertRaises(RuleViolation):
            accept_proposal(self.client, self.task, self.p1, self.dsn)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)

    def test_history_and_terms_immutable(self):
        a = accept_proposal(self.client, self.task, self.p1, self.dsn)
        for query, args in [
            ("DELETE FROM assignment_events WHERE assignment_id=%s", (a,)),
            ("UPDATE tasks SET title=%s WHERE task_id=%s", ("Changed", self.task)),
            ("UPDATE assignments SET agreed_amount=200 WHERE assignment_id=%s", (a,)),
        ]:
            with self.assertRaises(psycopg2.IntegrityError):
                self.scalar(query, args)

    def test_rollback_when_event_insert_fails(self):
        self.scalar("CREATE FUNCTION fail_event() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected failure'; END $$")
        self.scalar("CREATE TRIGGER fail_event BEFORE INSERT ON assignment_events FOR EACH ROW EXECUTE FUNCTION fail_event()")
        with self.assertRaises(psycopg2.Error):
            accept_proposal(self.client, self.task, self.p1, self.dsn)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)
        self.assertEqual(self.scalar("SELECT count(*) FROM proposals WHERE status='pending'"), 2)
        self.assertEqual(self.scalar("SELECT status FROM tasks WHERE task_id=%s", (self.task,)), "open")

    def test_delivery_reference_same_assignment(self):
        from app.services.workflow import change_assignment

        a = accept_proposal(self.client, self.task, self.p1, self.dsn)
        change_assignment(self.client, a, "fund", self.dsn)
        change_assignment(self.worker, a, "start", self.dsn)
        change_assignment(self.worker, a, "deliver", self.dsn, note="Delivered")
        e = self.scalar("SELECT event_id FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (a,))
        change_assignment(self.client, a, "revise", self.dsn, note="Please revise", delivery_id=e)
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar(
                "INSERT INTO assignment_events(assignment_id,event_type,actor_id,old_state,new_state,related_delivery_id) VALUES(%s,'completed',%s,'submitted','completed',%s)",
                (a, self.client, e),
            )

    def test_flask_public_pages(self):
        old = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = self.dsn
        try:
            client = create_app({"TESTING": True}).test_client()
            self.assertEqual(client.get("/health/db").status_code, 200)
            self.assertIn(b"Task", client.get("/tasks").data)
            self.assertEqual(client.get("/tasks?q=%27%3B%20DROP%20TABLE%20tasks%3B--").status_code, 200)
            self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)
        finally:
            if old is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = old


if __name__ == "__main__":
    unittest.main()
