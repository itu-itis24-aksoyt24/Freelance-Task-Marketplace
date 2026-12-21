"""Additional PostgreSQL regression tests: races, failures, privacy and bad inputs."""

import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import psycopg2
import test_integration as fixtures
import test_workflow as workflow_fixtures
from app import create_app
from app.db import transaction
from app.members import taner, erdem
from app.queries import run_query
from app.services.acceptance import accept_proposal, RuleViolation
from app.services.workflow import change_assignment


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL tests")
class AdditionalTests(unittest.TestCase):
    setUp = fixtures.DatabaseTests.setUp
    tearDown = fixtures.DatabaseTests.tearDown
    scalar = fixtures.DatabaseTests.scalar
    offer = fixtures.DatabaseTests.offer
    accept = workflow_fixtures.WorkflowTests.accept
    action = workflow_fixtures.WorkflowTests.action
    submit = workflow_fixtures.WorkflowTests.submit
    latest = workflow_fixtures.WorkflowTests.latest

    def race(self, *actions):
        barrier = Barrier(len(actions))

        def invoke(action):
            barrier.wait(timeout=10)
            try:
                action()
                return True
            except (RuleViolation, psycopg2.IntegrityError):
                return False

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            return list(pool.map(invoke, actions))

    def audit(self):
        source = (Path(__file__).resolve().parents[1] / "sql/004_data_audit.sql").read_text(encoding="utf-8")
        statements = [q.strip() for q in re.sub(r"--[^\n]*", "", source).split(";") if q.strip()]
        with transaction(self.dsn) as cur:
            for i, query in enumerate(statements):
                cur.execute(query)
                self.assertEqual(cur.fetchall(), [], f"Audit {chr(65+i)}")

    def fail_event(self, kind):
        # kind is a fixed test constant, never user input.
        self.scalar(f"""CREATE FUNCTION injected_failure() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF NEW.event_type='{kind}' THEN RAISE EXCEPTION 'injected failure'; END IF;
            RETURN NEW; END $$""")
        self.scalar("CREATE TRIGGER injected_failure BEFORE INSERT ON assignment_events FOR EACH ROW EXECUTE FUNCTION injected_failure()")

    def test_race_funding_against_cancellation(self):
        a = self.accept()
        result = self.race(lambda: self.action(self.client, a, "fund"), lambda: self.action(self.client, a, "cancel"))
        self.assertTrue(result[1])
        expected = "refunded" if result[0] else "cancelled"
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), expected)
        self.audit()

    def test_race_start_against_cancellation(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        result = self.race(lambda: self.action(self.worker, a, "start"), lambda: self.action(self.client, a, "cancel"))
        self.assertEqual(sum(result), 1)
        self.assertEqual(
            self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "in_progress" if result[0] else "cancelled"
        )
        self.audit()

    def test_race_two_deliveries(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        self.action(self.worker, a, "start")
        result = self.race(*(lambda: self.action(self.worker, a, "deliver", note="Delivered") for _ in range(4)))
        self.assertEqual(sum(result), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='delivery'"), 1)
        self.audit()

    def test_race_revision_against_approval(self):
        a = self.accept()
        delivery = self.submit(a)
        result = self.race(
            lambda: self.action(self.client, a, "revise", delivery_id=delivery, note="Fix heading"),
            lambda: self.action(self.client, a, "approve", delivery_id=delivery),
        )
        self.assertEqual(sum(result), 1)
        self.assertEqual(
            self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "in_progress" if result[0] else "completed"
        )
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE related_delivery_id=%s", (delivery,)), 1)
        self.audit()

    def test_race_duplicate_refunds(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        result = self.race(*(lambda: self.action(self.client, a, "cancel") for _ in range(4)))
        self.assertEqual(sum(result), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='payment_refunded'"), 1)
        self.audit()

    def test_race_duplicate_reviews(self):
        a = self.accept()
        self.action(self.client, a, "approve", delivery_id=self.submit(a))
        query = "INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,5,'Good')"
        result = self.race(*(lambda: self.scalar(query, (a, self.client, self.worker)) for _ in range(4)))
        self.assertEqual(sum(result), 1)
        self.audit()

    def test_suspension_committed_before_acceptance_is_observed(self):
        # A separate connection holds the account lock while acceptance starts.
        a_started = Barrier(2)
        with psycopg2.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.worker,))

                def attempt():
                    a_started.wait(timeout=10)
                    with self.assertRaises(RuleViolation):
                        self.accept()

                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(attempt)
                    a_started.wait(timeout=10)
                    conn.commit()
                    future.result(timeout=10)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)

    def test_funding_failure_rolls_back(self):
        a = self.accept()
        self.fail_event("payment_held")
        with self.assertRaises(psycopg2.Error):
            self.action(self.client, a, "fund")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "pending")
        self.audit()

    def test_refund_failure_rolls_back_work_payment_and_task(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        self.fail_event("payment_refunded")
        with self.assertRaises(psycopg2.Error):
            self.action(self.client, a, "cancel")
        self.assertEqual(self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "accepted")
        self.assertEqual(self.scalar("SELECT status FROM tasks WHERE task_id=%s", (self.task,)), "assigned")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "held")
        self.audit()

    def test_delivery_failure_rolls_back_state(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        self.action(self.worker, a, "start")
        self.fail_event("delivery")
        with self.assertRaises(psycopg2.Error):
            self.action(self.worker, a, "deliver", note="Delivery")
        self.assertEqual(self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "in_progress")
        self.audit()

    def test_revision_failure_rolls_back_decision(self):
        a = self.accept()
        d = self.submit(a)
        self.fail_event("revision")
        with self.assertRaises(psycopg2.Error):
            self.action(self.client, a, "revise", delivery_id=d, note="Fix")
        self.assertEqual(self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "submitted")
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE related_delivery_id=%s", (d,)), 0)
        self.audit()

    def test_cross_assignment_decision_rejected(self):
        a = self.accept()
        d = self.submit(a)
        task = self.scalar(
            """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,published_at)
            VALUES(%s,%s,'Other task','Brief',100,clock_timestamp()+interval '7 days','open',clock_timestamp()) RETURNING task_id""",
            (self.client, self.cat),
        )
        proposal = self.scalar(
            "INSERT INTO proposals(task_id,freelancer_id,proposed_amount,estimated_days,message) VALUES(%s,%s,90,2,'Offer') RETURNING proposal_id",
            (task, self.worker),
        )
        other = accept_proposal(self.client, task, proposal, self.dsn)
        other_delivery = self.submit(other)
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "approve", delivery_id=other_delivery)
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar(
                "INSERT INTO assignment_events(assignment_id,actor_id,event_type,related_delivery_id) VALUES(%s,%s,'completed',%s)",
                (a, self.client, other_delivery),
            )
        self.assertIsNotNone(d)
        self.audit()

    def test_hidden_and_decided_proposals_cannot_be_accepted(self):
        self.scalar("UPDATE tasks SET is_hidden=TRUE WHERE task_id=%s", (self.task,))
        with self.assertRaises(RuleViolation):
            self.accept()
        self.scalar("UPDATE tasks SET is_hidden=FALSE WHERE task_id=%s", (self.task,))
        self.scalar("UPDATE proposals SET status='withdrawn' WHERE proposal_id=%s", (self.p1,))
        with self.assertRaises(RuleViolation):
            self.accept()
        # Retaining an already accepted proposal is tested by competing acceptance.
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)

    def test_query_identity_cannot_be_overridden(self):
        a = self.accept()
        with transaction(self.dsn) as cur:
            self.assertEqual(run_query(cur, 2, self.other, user_id=self.client, assignment_id=a), [])
            self.assertEqual(run_query(cur, 1, self.other, user_id=self.client, task_id=self.task), [])

    def test_existing_timestamps_and_history_cannot_be_rewritten(self):
        a = self.accept()
        d = self.submit(a)
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("UPDATE assignments SET started_at=started_at+interval '1 second' WHERE assignment_id=%s", (a,))
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("UPDATE assignment_events SET actor_id=%s WHERE event_id=%s", (self.client, d))
        self.audit()

    def test_invalid_search_input_is_client_error(self):
        with patch.dict(os.environ, {"DATABASE_URL": self.dsn}):
            client = create_app({"TESTING": True}).test_client()
            for query in [{"q": "bad\x00text"}, {"page": "9" * 100}]:
                with self.subTest(query=query):
                    self.assertEqual(client.get("/tasks", query_string=query).status_code, 400)

    def test_public_task_content_is_html_escaped(self):
        self.scalar("UPDATE tasks SET title=%s WHERE task_id=%s", ("<script>alert('x')</script>", self.task))
        with patch.dict(os.environ, {"DATABASE_URL": self.dsn}):
            response = create_app({"TESTING": True}).test_client().get("/tasks")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"<script>", response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_unicode_literal_wildcards_and_quotes_search(self):
        title = "Çeviri %_\\' 漢字"
        self.scalar("UPDATE tasks SET title=%s WHERE task_id=%s", (title, self.task))
        with patch.dict(os.environ, {"DATABASE_URL": self.dsn}):
            client = create_app({"TESTING": True}).test_client()
            for query in ["Çeviri", "%_\\'", "漢字"]:
                response = client.get("/tasks", query_string={"q": query})
                self.assertEqual(response.status_code, 200)
                self.assertIn("Çeviri".encode(), response.data)
            response = client.get("/tasks", query_string={"q": "'; DROP TABLE tasks; --"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)

    def test_nul_text_rejected_before_database(self):
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                erdem.add_skill(cur, self.worker, "bad\x00skill")
        with self.assertRaises(RuleViolation):
            with transaction(self.dsn) as cur:
                taner.update_profile(cur, self.worker, "Worker", "bad\x00bio")
        a = self.accept()
        self.action(self.client, a, "fund")
        self.action(self.worker, a, "start")
        with self.assertRaises(RuleViolation):
            self.action(self.worker, a, "deliver", note="bad\x00note")
        self.audit()

    def test_invalid_url_ports_and_control_characters_rejected(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        self.action(self.worker, a, "start")
        for url in ["https://example.com:bad/file", "https://example.com:99999/file", "https://exa\x00mple.com/file"]:
            with self.subTest(url=url):
                with self.assertRaises(RuleViolation):
                    self.action(self.worker, a, "deliver", delivery_url=url)
                self.assertEqual(self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "in_progress")
        self.audit()
