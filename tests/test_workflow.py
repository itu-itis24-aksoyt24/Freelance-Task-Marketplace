"""Real PostgreSQL tests for the revised foundation; no payment provider involved."""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor

import psycopg2
import test_integration as fixtures
from app.services.acceptance import accept_proposal, RuleViolation
from app.services.workflow import change_assignment


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL tests")
class WorkflowTests(unittest.TestCase):
    setUp = fixtures.DatabaseTests.setUp
    tearDown = fixtures.DatabaseTests.tearDown
    scalar = fixtures.DatabaseTests.scalar
    offer = fixtures.DatabaseTests.offer

    def accept(self):
        return accept_proposal(self.client, self.task, self.p1, self.dsn)

    def action(self, actor, assignment, action, **values):
        return change_assignment(actor, assignment, action, self.dsn, **values)

    def submit(self, assignment):
        self.action(self.client, assignment, "fund")
        self.action(self.worker, assignment, "start")
        self.action(self.worker, assignment, "deliver", note="Delivered")
        return self.latest(assignment)

    def latest(self, assignment):
        return self.scalar("SELECT max(event_id) FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (assignment,))

    def test_complete_revision_and_atomic_release(self):
        a = self.accept()
        first = self.submit(a)
        self.action(self.client, a, "revise", delivery_id=first, note="Please correct heading")
        self.action(self.worker, a, "deliver", delivery_url="https://example.com/final")
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "approve", delivery_id=first)
        row = self.action(self.client, a, "approve", delivery_id=self.latest(a))
        self.assertEqual((row["status"], row["payment_status"]), ("completed", "paid"))
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE assignment_id=%s", (a,)), 9)
        self.assertEqual(
            self.scalar("SELECT actor_id FROM assignment_events WHERE assignment_id=%s AND event_type='started'", (a,)), self.worker
        )
        self.assertEqual(
            self.scalar("SELECT old_state FROM assignment_history WHERE assignment_id=%s AND event_type='payment_paid'", (a,)), "held"
        )
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "approve", delivery_id=self.latest(a))

    def test_funding_required_and_duplicate_funding_rejected(self):
        a = self.accept()
        with self.assertRaises(RuleViolation):
            self.action(self.worker, a, "start")
        self.action(self.client, a, "fund")
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "fund")
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='payment_held'"), 1)

    def test_refund_before_start(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        row = self.action(self.client, a, "cancel")
        self.assertEqual((row["status"], row["payment_status"]), ("cancelled", "refunded"))
        self.assertEqual(self.scalar("SELECT status FROM tasks WHERE task_id=%s", (self.task,)), "closed")
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "cancel")
        with self.assertRaises(RuleViolation):
            accept_proposal(self.client, self.task, self.p2, self.dsn)

    def test_unfunded_cancel_is_not_refund(self):
        a = self.accept()
        row = self.action(self.client, a, "cancel")
        self.assertEqual(row["payment_status"], "cancelled")
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='payment_refunded'"), 0)

    def test_participant_permissions_and_suspension(self):
        a = self.accept()
        for actor, action in [(self.worker, "fund"), (self.other, "cancel"), (self.client, "start")]:
            with self.assertRaises(RuleViolation):
                self.action(actor, a, action)
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.client,))
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "fund")

    def test_suspended_bidder_cannot_be_selected(self):
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.worker,))
        with self.assertRaises(RuleViolation):
            self.accept()
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)

    def test_no_cancel_after_start_and_delivery_validation(self):
        a = self.accept()
        self.action(self.client, a, "fund")
        self.action(self.worker, a, "start")
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "cancel")
        for values in [{}, {"note": " "}, {"delivery_url": "javascript:alert(1)"}, {"delivery_url": "https://"}]:
            with self.assertRaises(RuleViolation):
                self.action(self.worker, a, "deliver", **values)
        self.action(self.worker, a, "deliver", note="Delivered")
        with self.assertRaises(RuleViolation):
            self.action(self.client, a, "revise", delivery_id=self.latest(a))

    def test_release_failure_rolls_back_completion(self):
        a = self.accept()
        delivery = self.submit(a)
        self.scalar("""CREATE FUNCTION fail_release() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF NEW.event_type='payment_paid' THEN RAISE EXCEPTION 'injected release failure'; END IF;
            RETURN NEW; END $$""")
        self.scalar("CREATE TRIGGER fail_release BEFORE INSERT ON assignment_events FOR EACH ROW EXECUTE FUNCTION fail_release()")
        with self.assertRaises(psycopg2.Error):
            self.action(self.client, a, "approve", delivery_id=delivery)
        self.assertEqual(self.scalar("SELECT status FROM assignments WHERE assignment_id=%s", (a,)), "submitted")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "held")
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type IN ('completed','payment_paid')"), 0)

    def test_state_matrix_and_history_mapping(self):
        a = self.accept()
        for fragment in ["payment_status='paid'", "payment_status='refunded'", "status='in_progress',started_at=clock_timestamp()"]:
            with self.assertRaises(psycopg2.IntegrityError):
                self.scalar("UPDATE assignments SET " + fragment + " WHERE assignment_id=%s", (a,))
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar(
                """INSERT INTO assignment_events(assignment_id,actor_id,event_type)
                VALUES(%s,%s,'payment_paid')""", (a, self.client),
            )

    def test_reviews_require_completed_participants(self):
        a = self.accept()
        query = "INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,5,'Good work')"
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar(query, (a, self.client, self.worker))
        d = self.submit(a)
        self.action(self.client, a, "approve", delivery_id=d)
        self.scalar(query, (a, self.client, self.worker))
        self.scalar(query, (a, self.worker, self.client))
        for reviewer, reviewee in [(self.other, self.worker), (self.client, self.worker), (self.client, self.client)]:
            with self.assertRaises(psycopg2.IntegrityError):
                self.scalar(query, (a, reviewer, reviewee))
        self.assertEqual(self.scalar("SELECT count(*) FROM reviews WHERE assignment_id=%s", (a,)), 2)

    def test_concurrent_funding_and_release(self):
        a = self.accept()

        def fund(_):
            try:
                self.action(self.client, a, "fund")
                return True
            except RuleViolation:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(fund, range(2))), 1)
        self.action(self.worker, a, "start")
        self.action(self.worker, a, "deliver", note="Delivered")
        delivery = self.latest(a)

        def approve(_):
            try:
                self.action(self.client, a, "approve", delivery_id=delivery)
                return True
            except RuleViolation:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(approve, range(2))), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='payment_paid'"), 1)
