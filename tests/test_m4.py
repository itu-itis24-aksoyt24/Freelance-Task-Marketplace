"""Session 1 regressions. Each test uses its own disposable PostgreSQL schema."""
import os
import re
import unittest

import psycopg2
import test_web
from app.db import transaction


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL tests")
class FinalWorkflowTests(unittest.TestCase):
    setUp = test_web.WebTests.setUp
    tearDown = test_web.WebTests.tearDown
    scalar = test_web.WebTests.scalar
    offer = test_web.WebTests.offer
    page = test_web.WebTests.page
    post = test_web.WebTests.post
    identity = test_web.WebTests.identity
    agreement = test_web.WebTests.agreement
    accept_offer = test_web.WebTests.accept_offer

    def test_invalid_task_keeps_values_and_reports_all_errors(self):
        self.identity(self.client)
        form = dict(category_id=self.cat, title="Short story", description="Keep my brief", budget="-5",
                    deadline="2000-01-01T12:00", publish="on")
        for path in ["/tasks/new", f"/tasks/{self.task}/edit"]:
            body = self.post(path, form, 400).data
            for phrase in [b"Keep my brief", b"Short story", b"positive budget", b"future deadline"]:
                self.assertIn(phrase, body)
        self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)
        self.assertEqual(self.scalar("SELECT title FROM tasks"), "Task")

    def test_invalid_numbers_and_dates_do_not_create_records(self):
        self.identity(self.client)
        form = dict(category_id=self.cat, title="Brief", description="Translate this", budget="100", deadline="2035-01-01T12:00")
        for values in [dict(budget="1_00"), dict(budget="0.001"), dict(budget="1e5000"), dict(category_id="1_0"),
                       dict(deadline="9999-12-31T23:59-10:00"), dict(deadline="2035")]:
            self.post("/tasks/new", {**form, **values}, 400)
        self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)

    def test_duplicate_registration_keeps_name_but_never_password(self):
        data = dict(email="C@example.com", display_name="Test name", password="Never display me")
        body = self.post("/register", data, 409).data
        self.assertIn(b"already registered", body)
        self.assertIn(b"Test name", body)
        self.assertNotIn(b"Never display me", body)

    def test_offer_changed_in_other_session_requires_new_comparison(self):
        self.identity(self.client)
        path = f"/tasks/{self.task}/accept/{self.p1}"
        html = self.page(f"/tasks/{self.task}").data
        version = re.search(rb'name="offer_version" value="([^"]+)"', html)[1].decode()
        self.identity(self.worker)
        self.post(f"/proposals/{self.p1}/edit", dict(price="95", days="3", message="Revised"))
        self.identity(self.client)
        self.post(path, {}, 400)
        self.assertIn(b"proposal has changed", self.post(path, dict(offer_version=version), 400).data)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)
        self.accept_offer(self.task, self.p1)
        self.assertEqual(self.scalar("SELECT agreed_amount FROM assignments"), 95)

    def test_suspended_post_fails_before_any_change(self):
        self.identity(self.worker)
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.worker,))
        self.post("/profile", dict(display_name="Blocked"), 403)
        self.assertEqual(self.scalar("SELECT display_name FROM users WHERE user_id=%s", (self.worker,)), "Worker")
        with self.browser.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_hidden_offer_can_be_withdrawn_from_dashboard(self):
        self.scalar("UPDATE tasks SET is_hidden=true")
        self.identity(self.worker)
        html = self.page("/dashboard").data
        self.assertIn(b"Withdraw proposal", html)
        self.assertNotIn(f'href="/tasks/{self.task}"'.encode(), html)
        self.post(f"/proposals/{self.p1}/withdraw")
        self.assertIn(b"withdrawn", self.page("/dashboard").data)

    def test_expired_task_does_not_offer_invalid_actions(self):
        self.scalar("UPDATE tasks SET deadline=created_at + interval '1 microsecond'")
        self.identity(self.worker)
        html = self.page(f"/tasks/{self.task}").data
        self.assertNotIn(b"Update proposal", html)
        self.assertIn(b"Withdraw proposal", html)
        self.identity(self.client)
        self.assertNotIn(b"Accept this proposal", self.page(f"/tasks/{self.task}").data)

    def test_incomplete_agreement_fails_at_commit(self):
        with self.assertRaises(psycopg2.IntegrityError):
            with transaction(self.dsn) as cur:
                cur.execute("UPDATE tasks SET status='assigned'")
                cur.execute("UPDATE proposals SET status=CASE WHEN proposal_id=%s THEN 'accepted' ELSE 'rejected' END", (self.p1,))
                cur.execute("""INSERT INTO assignments(task_id,proposal_id,agreed_amount,agreed_duration_days)
                               VALUES(%s,%s,90,2)""", (self.task, self.p1))
        self.assertEqual(self.scalar("SELECT count(*) FROM assignments"), 0)
        self.assertEqual(self.scalar("SELECT status FROM tasks"), "open")

    def test_missing_payment_event_rolls_back(self):
        self.agreement()
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("UPDATE assignments SET payment_status='held'")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments"), "pending")

    def test_no_deleting_published_task_even_without_proposals(self):
        self.scalar("DELETE FROM proposals")
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("DELETE FROM tasks")
        self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)

    def test_reversal_uses_original_report_and_preserves_history(self):
        self.identity(self.worker)
        for reason in ("Check listing", "Second report"):
            self.post("/reports", dict(target_type="task", target_id=self.task, reason=reason))
        first = self.scalar("SELECT min(report_id) FROM reports")
        second = self.scalar("SELECT max(report_id) FROM reports")
        self.identity(self.admin)
        self.post(f"/admin/reports/{first}", dict(action="hide", reason="Hidden for review"))
        self.post(f"/admin/reports/{second}", dict(action="dismiss", reason="Duplicate"))
        self.post(f"/admin/reports/{second}", dict(action="restore", reason="Wrong report"), 400)
        self.assertTrue(self.scalar("SELECT is_hidden FROM tasks"))
        self.post(f"/admin/reports/{first}", dict(action="restore", reason="Appeal accepted"))
        for path in ["/admin/reports", "/reports"]:
            if path == "/reports":
                self.identity(self.worker)
            html = self.page(path).data
            self.assertIn(b"Hidden for review", html)
            self.assertIn(b"Appeal accepted", html)
            self.assertNotIn(b"Wrong report", html)

    def test_failed_delivery_rolls_back_and_shows_safe_message(self):
        a = self.agreement()
        self.post(f"/assignments/{a}/fund")
        self.identity(self.worker)
        self.post(f"/assignments/{a}/start")
        self.scalar("""CREATE FUNCTION fail_write() RETURNS trigger LANGUAGE plpgsql AS $$
                       BEGIN RAISE EXCEPTION 'internal diagnostic'; END $$""")
        self.scalar("CREATE TRIGGER simulated_failure BEFORE INSERT ON assignment_events FOR EACH ROW EXECUTE FUNCTION fail_write()")
        html = self.post(f"/assignments/{a}/deliver", dict(note="Final"), 503).data
        self.assertNotIn(b"internal diagnostic", html)
        self.assertEqual(self.scalar("SELECT status FROM assignments"), "in_progress")
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events WHERE event_type='delivery'"), 0)

    def test_rating_summary_and_feedback_prompt_after_completion(self):
        a = self.agreement()
        self.post(f"/assignments/{a}/fund")
        self.identity(self.worker)
        self.post(f"/assignments/{a}/start")
        self.post(f"/assignments/{a}/deliver", {"note": "Ready to review"})
        delivery = self.scalar("SELECT max(event_id) FROM assignment_events")
        self.identity(self.client)
        self.post(f"/assignments/{a}/approve", {"delivery_id": delivery})
        self.assertIn(b"Leave feedback", self.page("/dashboard").data)
        self.post(f"/assignments/{a}/review", dict(rating=4, review_text="Good"))
        self.assertNotIn(b"Leave feedback", self.page("/dashboard").data)
        task = test_web.WebTests.new_task(self)
        self.identity(self.worker)
        self.assertIn(b"Leave feedback", self.page("/dashboard").data)
        self.post(f"/tasks/{task}/proposals", dict(message="Ready", price=120, days=1, task_version=test_web.WebTests.task_version(self, task)))
        self.identity(self.client)
        self.assertIn(b"4.00", self.page(f"/tasks/{task}").data)

    def test_unauthorized_account_cannot_record_moderation_action(self):
        self.identity(self.worker)
        self.post("/reports", dict(target_type="task", target_id=self.task, reason="Check"))
        with self.assertRaises(psycopg2.IntegrityError):
            self.scalar("""INSERT INTO moderation_actions(report_id,admin_id,action_type,reason)
                           SELECT report_id,%s,'hide','Not authorized' FROM reports""", (self.client,))
        self.assertEqual(self.scalar("SELECT count(*) FROM moderation_actions"), 0)

    def test_q05_repeated_reports_and_q06_private_history(self):
        from app.queries import run_query

        self.identity(self.worker)
        self.post("/reports", dict(target_type="task", target_id=self.task, reason="First report"))
        first = self.scalar("SELECT report_id FROM reports")
        self.identity(self.admin)
        self.post(f"/admin/reports/{first}", dict(action="dismiss", reason="No issue"))
        self.identity(self.other)
        self.post("/reports", dict(target_type="task", target_id=self.task, reason="Second report"))
        with transaction(self.dsn) as cur:
            row = run_query(cur, 5, self.admin)[0]
            self.assertEqual((row["earlier_reports"], row["latest_target_action"]), (1, "dismiss"))
            own = run_query(cur, 6, self.other)
            self.assertEqual([r["reason"] for r in own], ["Second report"])
            self.assertIsNone(own[0]["decision_reason"])

    def test_unavailable_bidders_cannot_be_accepted(self):
        self.identity(self.client)
        self.scalar("UPDATE users SET account_status='suspended' WHERE user_id=%s", (self.worker,))
        html = self.page(f"/tasks/{self.task}").data
        self.assertNotIn(f'/accept/{self.p1}"'.encode(), html)
        self.assertIn(f'/accept/{self.p2}"'.encode(), html)

    def test_latest_cards_use_public_search(self):
        self.assertIn(b'href="/tasks/1"', self.page("/").data)
        self.scalar("UPDATE tasks SET is_hidden=true")
        self.assertNotIn(b'href="/tasks/1"', self.page("/").data)

    def test_sign_in_returns_to_listing_or_post_form(self):
        data = {"email": "c@example.com", "password": test_web.PASSWORD}
        self.assertEqual(self.post("/login?task=1", data).location, "/tasks/1")
        self.post("/logout")
        target = self.browser.get("/tasks/new").location
        self.assertEqual(self.post(target, data).location, "/tasks/new")

    def test_task_card_escapes_brief_and_formats_budget(self):
        self.scalar("UPDATE tasks SET description='<b>Special</b>', budget=1030.50")
        body = self.page("/tasks").data
        self.assertIn(b"&lt;b&gt;Special&lt;/b&gt;", body)
        self.assertIn(b"1,030.50 TRY", body)
        self.assertNotIn(b"<b>Special</b>", body)

    def test_pagination_keeps_filters(self):
        self.scalar("""INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,published_at,created_at)
            SELECT %s,%s,'Translation '||n,'Details',100,now()+interval '3 days','open',statement_timestamp(),statement_timestamp()
            FROM generate_series(1,24) AS n""", (self.client, self.cat))
        page = self.page("/tasks?q=Translation&maximum=120&sort=budget_low")
        self.assertEqual(page.data.count(b'class="listing panel"'), 20)
        self.assertIn(b"page=2&amp;q=Translation&amp;maximum=120&amp;sort=budget_low", page.data)

    def test_pending_offers_lock_brief_until_all_withdraw(self):
        form = dict(title="New scope", description="100 pages", category_id=self.cat,
                    budget=300, deadline="2035-01-01T12:00")
        for bidder, proposal in [(self.worker, self.p1), (self.other, self.p2)]:
            self.identity(self.client)
            self.post(f"/tasks/{self.task}/edit", form, 400)
            self.assertEqual(self.scalar("SELECT title FROM tasks"), "Task")
            self.identity(bidder)
            self.post(f"/proposals/{proposal}/withdraw")
        self.identity(self.client)
        self.post(f"/tasks/{self.task}/edit", form)
        self.assertEqual(self.scalar("SELECT title FROM tasks"), "New scope")

    def test_bid_requires_current_brief(self):
        task = test_web.WebTests.new_task(self)
        self.identity(self.worker)
        old = test_web.WebTests.task_version(self, task)
        self.identity(self.client)
        self.post(f"/tasks/{task}/edit", dict(title="New scope", description="100 pages",
                  category_id=self.cat, budget=300, deadline="2035-01-01T12:00"))
        self.identity(self.worker)
        path = f"/tasks/{task}/proposals"
        bid = dict(price=200, days=3, message="Ready")
        self.post(path, bid, 400)
        self.post(path, dict(bid, task_version=old), 400)
        self.assertEqual(self.scalar("SELECT count(*) FROM proposals WHERE task_id=%s", (task,)), 0)
        self.post(path, dict(bid, task_version=test_web.WebTests.task_version(self, task)))

    def test_current_inactive_category_can_stay_on_open_task(self):
        self.scalar("DELETE FROM proposals")
        self.scalar("UPDATE categories SET is_active=false")
        self.identity(self.client)
        path = f"/tasks/{self.task}/edit"
        self.assertIn(b"Translation (current only)", self.page(path).data)
        form = dict(title="Edited brief", description="Details", budget="300", category_id=self.cat,
                    deadline="2035-01-01T12:00")
        self.post(path, form)
        self.assertEqual(self.scalar("SELECT title FROM tasks"), "Edited brief")
        self.assertEqual(self.scalar("SELECT category_id FROM tasks"), self.cat)
        self.assertNotIn(b"Translation (current only)", self.page("/tasks/new").data)
        self.post("/tasks/new", form, 400)
        self.assertEqual(self.scalar("SELECT count(*) FROM tasks"), 1)

    def test_open_task_cannot_switch_to_another_inactive_category(self):
        inactive = self.scalar("INSERT INTO categories(name,is_active) VALUES('Retired',false) RETURNING category_id")
        self.identity(self.client)
        form = dict(title="Edited brief", description="Details", budget="300", category_id=inactive,
                    deadline="2035-01-01T12:00")
        self.post(f"/tasks/{self.task}/edit", form, 400)
        self.assertEqual(self.scalar("SELECT category_id FROM tasks"), self.cat)
        self.assertEqual(self.scalar("SELECT title FROM tasks"), "Task")

    def test_draft_cannot_publish_after_category_deactivation(self):
        self.identity(self.client)
        form = dict(title="New draft", description="Details", budget="300", category_id=self.cat,
                    deadline="2035-01-01T12:00")
        self.post("/tasks/new", form)
        draft = self.scalar("SELECT task_id FROM tasks WHERE status='draft'")
        self.scalar("UPDATE categories SET is_active=false")
        self.post(f"/tasks/{draft}/publish", expected=400)
        self.assertEqual(self.scalar("SELECT status FROM tasks WHERE task_id=%s", (draft,)), "draft")

    def test_demo_accounts_require_exact_email(self):
        from scripts.demo_refs import demo_users
        for name in ("client", "freelancer", "newcomer", "admin"):
            for domain in ("example.com", "other.example"):
                self.scalar("""INSERT INTO users(email,password_hash,display_name)
                               VALUES(%s,'test-only','Demo') ON CONFLICT DO NOTHING""", (name+"@"+domain,))
        with transaction(self.dsn) as cur:
            users = demo_users(cur)
        for name, uid in users.items():
            self.assertEqual(self.scalar("SELECT email FROM users WHERE user_id=%s", (uid,)), name+"@example.com")

    def test_cli_uses_client_listing_even_after_rename(self):
        from scripts.demo_refs import sample_listing
        with transaction(self.dsn) as cur:
            self.assertEqual(sample_listing(cur, self.client), self.task)
            with self.assertRaises(ValueError):
                sample_listing(cur, self.worker)
            with self.assertRaises(ValueError):
                sample_listing(cur, self.client, for_write=True)
