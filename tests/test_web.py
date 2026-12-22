"""M3 HTTP/form tests against real PostgreSQL, with CSRF enabled."""

import os, re, unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from app import create_app
import test_integration as fixtures

PASSWORD = "M3-Test-Password-2026"
PASSWORD_HASH = generate_password_hash(PASSWORD)


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL web tests")
class WebTests(unittest.TestCase):
    scalar = fixtures.DatabaseTests.scalar
    offer = fixtures.DatabaseTests.offer

    def setUp(self):
        fixtures.DatabaseTests.setUp(self)
        self.env = patch.dict(os.environ, {"DATABASE_URL": self.dsn})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test-key-not-for-deployment"})
        self.browser = self.app.test_client()
        self.admin = self.scalar(
            "INSERT INTO users(email,password_hash,display_name,is_admin) VALUES('admin@example.com',%s,'Admin',TRUE) RETURNING user_id",
            (PASSWORD_HASH,),
        )
        self.scalar("UPDATE users SET password_hash=%s", (PASSWORD_HASH,))

    def tearDown(self):
        fixtures.DatabaseTests.tearDown(self)

    def identity(self, uid):
        with self.browser.session_transaction() as session:
            session.clear()
            session["user_id"] = uid
            session["_csrf"] = "test-token"

    def post(self, url, values=None, expected=302):
        with self.browser.session_transaction() as session:
            token = session.setdefault("_csrf", "test-token")
        result = self.browser.post(url, data={"_csrf": token, **(values or {})})
        self.assertEqual(result.status_code, expected, result.data.decode()[:1000])
        return result

    def page(self, url):
        r = self.browser.get(url)
        self.assertEqual(r.status_code, 200, r.data.decode()[:1000])
        return r

    def task_version(self, task):
        page = self.page(f"/tasks/{task}").data
        return re.search(rb'name="task_version" value="([^"]+)"', page)[1].decode()

    def new_task(self):
        self.identity(self.client)
        r = self.post(
            "/tasks/new",
            {
                "category_id": self.cat, "title": "Web project", "description": "Translate a short brochure.", "budget": "1000",
                "deadline": "2035-01-01T12:00", "publish": "on",
            },
        )
        return int(r.location.rsplit("/", 1)[1])

    def accept_offer(self, task, proposal):
        html = self.page(f"/tasks/{task}").get_data(as_text=True)
        pattern = rf'action="/tasks/{task}/accept/{proposal}".*?name="offer_version" value="([^"]+)"'
        version = re.search(pattern, html, re.S).group(1)
        return self.post(f"/tasks/{task}/accept/{proposal}", {"offer_version": version})

    def agreement(self):
        self.identity(self.client)
        r = self.accept_offer(self.task, self.p1)
        return int(r.location.rsplit("/", 1)[1])

    def test_register_login_logout_csrf_and_admin_injection(self):
        self.page("/register")
        self.assertEqual(self.browser.post("/register", data={"email": "bad@example.com"}).status_code, 400)
        self.post(
            "/register",
            {"email": " New@Example.com ", "display_name": "New Member", "password": PASSWORD, "is_admin": "true", "user_id": self.admin},
        )
        uid = self.scalar("SELECT user_id FROM users WHERE email='new@example.com'")
        self.assertFalse(self.scalar("SELECT is_admin FROM users WHERE user_id=%s", (uid,)))
        self.assertNotEqual(self.scalar("SELECT password_hash FROM users WHERE user_id=%s", (uid,)), PASSWORD)
        self.page("/dashboard")
        self.post("/logout")
        self.post("/login", {"email": "new@example.com", "password": "wrong"}, 400)
        self.post("/login", {"email": "new@example.com", "password": PASSWORD})
        self.page("/dashboard")
        self.post("/logout")
        self.post("/register", {"email": "new@example.com", "display_name": "Duplicate", "password": PASSWORD}, 409)

    def test_full_marketplace_flow_through_flask(self):
        task = self.new_task()
        self.page(f"/tasks/{task}")
        self.identity(self.worker)
        self.post(f"/tasks/{task}/proposals", {"task_version": self.task_version(task), "price": "900", "days": "3", "message": "I can translate this."})
        proposal = self.scalar("SELECT proposal_id FROM proposals WHERE task_id=%s", (task,))
        self.post(f"/proposals/{proposal}/edit", {"price": "850", "days": "3", "message": "Updated offer"})
        self.identity(self.client)
        self.assertIn(b"850", self.page(f"/tasks/{task}").data)
        r = self.accept_offer(task, proposal)
        a = int(r.location.rsplit("/", 1)[1])
        self.page(f"/assignments/{a}")
        self.post(f"/assignments/{a}/fund")
        self.identity(self.worker)
        self.page(f"/assignments/{a}")
        self.post(f"/assignments/{a}/start")
        self.post(f"/assignments/{a}/deliver", {"note": "First delivery"})
        d = self.scalar("SELECT max(event_id) FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (a,))
        self.identity(self.client)
        self.page(f"/assignments/{a}")
        self.post(f"/assignments/{a}/revise", {"delivery_id": d, "note": "Fix the heading"})
        self.identity(self.worker)
        self.post(f"/assignments/{a}/deliver", {"delivery_url": "https://example.com/final"})
        d = self.scalar("SELECT max(event_id) FROM assignment_events WHERE assignment_id=%s AND event_type='delivery'", (a,))
        self.identity(self.client)
        self.post(f"/assignments/{a}/approve", {"delivery_id": d})
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "paid")
        self.post(f"/assignments/{a}/review", {"rating": 5, "review_text": "Excellent work"})
        self.identity(self.worker)
        self.post(f"/assignments/{a}/review", {"rating": 4, "review_text": "Clear requirements"})
        self.page(f"/assignments/{a}")
        self.page("/dashboard")
        self.page(f"/profiles/{self.worker}")
        self.assertEqual(self.scalar("SELECT count(*) FROM reviews WHERE assignment_id=%s", (a,)), 2)

    def test_private_pages_and_forged_actor_ids(self):
        a = self.agreement()
        self.identity(self.other)
        self.assertEqual(self.browser.get(f"/assignments/{a}").status_code, 404)
        self.post(f"/assignments/{a}/fund", {"actor_id": self.client, "user_id": self.client}, 400)
        self.assertEqual(self.browser.get("/admin/reports").status_code, 403)
        self.post(f"/tasks/{self.task}/close", {"actor_id": self.client}, 400)
        self.post("/logout")
        self.assertEqual(self.browser.get("/dashboard").status_code, 302)
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "pending")

    def test_both_cancellation_paths_via_web(self):
        a = self.agreement()
        self.post(f"/assignments/{a}/cancel")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "cancelled")
        task = self.new_task()
        self.identity(self.worker)
        self.post(f"/tasks/{task}/proposals", {"task_version": self.task_version(task), "price": 90, "days": 2, "message": "Offer"})
        p = self.scalar("SELECT proposal_id FROM proposals WHERE task_id=%s", (task,))
        self.identity(self.client)
        r = self.accept_offer(task, p)
        a = int(r.location.rsplit("/", 1)[1])
        self.post(f"/assignments/{a}/fund")
        self.post(f"/assignments/{a}/cancel")
        self.assertEqual(self.scalar("SELECT payment_status FROM assignments WHERE assignment_id=%s", (a,)), "refunded")
        self.post(f"/assignments/{a}/cancel", expected=400)

    def test_task_edit_close_delete_and_proposal_withdraw(self):
        self.identity(self.client)
        r = self.post(
            "/tasks/new",
            {"category_id": self.cat, "title": "Draft", "description": "Details", "budget": 20, "deadline": "2035-01-01T12:00"},
        )
        draft = int(r.location.rsplit("/", 1)[1])
        self.page(f"/tasks/{draft}/edit")
        self.identity(self.other)
        self.assertEqual(self.browser.get(f"/tasks/{draft}").status_code, 404)
        self.identity(self.client)
        self.post(
            f"/tasks/{draft}/edit",
            {"category_id": self.cat, "title": "Changed", "description": "Details", "budget": 25, "deadline": "2035-01-01T12:00"},
        )
        self.post(f"/tasks/{draft}/delete")
        self.assertEqual(self.scalar("SELECT count(*) FROM tasks WHERE task_id=%s", (draft,)), 0)
        self.identity(self.worker)
        self.post(f"/proposals/{self.p1}/withdraw")
        self.assertEqual(self.scalar("SELECT status FROM proposals WHERE proposal_id=%s", (self.p1,)), "withdrawn")
        self.identity(self.client)
        self.post(f"/tasks/{self.task}/close")
        self.assertEqual(self.scalar("SELECT status FROM proposals WHERE proposal_id=%s", (self.p2,)), "rejected")
        self.post(f"/tasks/{self.task}/publish", expected=400)

    def test_profile_entry_crud_and_public_privacy(self):
        self.identity(self.worker)
        self.page(f"/profiles/{self.worker}")
        self.post("/profile", {"display_name": "Updated Worker", "biography": "Available for work"})
        self.post("/profile/entries", {"entry_type": "skill", "label": "Editing"})
        entry = self.scalar("SELECT entry_id FROM profile_entries WHERE user_id=%s", (self.worker,))
        self.post(f"/profile/entries/{entry}/edit", {"entry_type": "portfolio", "label": "Examples", "url": "https://example.com/work"})
        self.identity(self.other)
        self.post(f"/profile/entries/{entry}/delete", expected=400)
        content = self.page(f"/profiles/{self.worker}").data
        self.assertNotIn(b"w@example.com", content)
        self.assertNotIn(PASSWORD_HASH.encode(), content)
        self.identity(self.worker)
        self.post(f"/profile/entries/{entry}/delete")
        self.assertEqual(self.scalar("SELECT count(*) FROM profile_entries"), 0)

    def test_reports_moderation_hide_restore_and_privacy(self):
        self.identity(self.worker)
        self.post("/reports", {"target_type": "task", "target_id": self.task, "reason": "Please clarify scope"})
        report = self.scalar("SELECT report_id FROM reports")
        self.assertIn(b"Please clarify scope", self.page("/reports").data)
        self.identity(self.other)
        self.assertNotIn(b"Please clarify scope", self.page("/reports").data)
        self.identity(self.admin)
        self.page("/admin/reports")
        self.post(f"/admin/reports/{report}", {"action": "hide", "reason": "Misleading details"})
        self.assertTrue(self.scalar("SELECT is_hidden FROM tasks WHERE task_id=%s", (self.task,)))
        self.page("/admin/reports")
        self.post(f"/admin/reports/{report}", {"action": "restore", "reason": "Details clarified"})
        self.assertFalse(self.scalar("SELECT is_hidden FROM tasks WHERE task_id=%s", (self.task,)))
        self.assertEqual(self.scalar("SELECT count(*) FROM moderation_actions WHERE report_id=%s", (report,)), 2)

    def test_suspension_invalidates_existing_session(self):
        self.identity(self.client)
        self.post("/reports", {"target_type": "user", "target_id": self.worker, "reason": "Spam"})
        report = self.scalar("SELECT report_id FROM reports")
        worker_browser = self.app.test_client()
        with worker_browser.session_transaction() as session:
            session["user_id"] = self.worker
            session["_csrf"] = "worker-token"
        self.identity(self.admin)
        self.post(f"/admin/reports/{report}", {"action": "suspend", "reason": "Confirmed spam"})
        self.assertEqual(worker_browser.get("/dashboard").status_code, 403)
        self.post(f"/admin/reports/{report}", {"action": "reactivate", "reason": "Appeal accepted"})
        self.assertEqual(self.scalar("SELECT account_status FROM users WHERE user_id=%s", (self.worker,)), "active")

    def test_admin_categories_crud_and_fk_guard(self):
        self.identity(self.admin)
        self.page("/admin/categories")
        self.post("/admin/categories", {"name": "Writing"})
        category = self.scalar("SELECT category_id FROM categories WHERE name='Writing'")
        self.post(f"/admin/categories/{category}/edit", {"name": "Copywriting", "is_active": "on"})
        self.post(f"/admin/categories/{category}/delete")
        self.post(f"/admin/categories/{self.cat}/delete", expected=409)
        self.post(f"/admin/categories/{self.cat}/edit", {"name": "Translation"})
        self.identity(self.client)
        self.post(
            "/tasks/new",
            {"category_id": self.cat, "title": "Blocked", "description": "Brief", "budget": 10, "deadline": "2035-01-01T12:00"}, 400,
        )

    def test_search_count_pagination_filters_sort(self):
        self.scalar(
            """INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,published_at,created_at)
          SELECT %s,%s,'Search item '||n,'Brief',n*10,clock_timestamp()+interval '7 days','open',statement_timestamp(),statement_timestamp()
          FROM generate_series(1,30) n""",
            (self.client, self.cat),
        )
        response = self.page("/tasks?q=Search&minimum=100&maximum=200&sort=budget_high")
        self.assertIn(b"11 available tasks", response.data)
        self.assertLess(response.data.index(b"Search item 20"), response.data.index(b"Search item 10"))
        self.assertIn(b"30 available tasks", self.page("/tasks?q=Search&page=2").data)
        self.assertEqual(self.browser.get("/tasks?sort=title;DROP%20TABLE%20tasks").status_code, 400)

    def test_csrf_rejects_other_sessions_and_get_does_not_write(self):
        a = self.agreement()
        before = self.scalar("SELECT count(*) FROM assignment_events")
        self.assertEqual(self.browser.get(f"/assignments/{a}/fund").status_code, 405)
        self.assertEqual(self.browser.post(f"/assignments/{a}/fund", data={"_csrf": "wrong"}).status_code, 400)
        self.assertEqual(self.browser.post(f"/assignments/{a}/fund", data={"_csrf": "yanlış"}).status_code, 400)
        self.assertEqual(self.scalar("SELECT count(*) FROM assignment_events"), before)
