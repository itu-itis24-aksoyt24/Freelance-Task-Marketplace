import unittest
from unittest.mock import patch
from contextlib import contextmanager
from app import create_app


class SmokeTests(unittest.TestCase):
    def test_landing(self):
        c = create_app({"TESTING": True}).test_client()
        self.assertEqual(c.get("/").status_code, 200)

    def test_search_is_bound_and_escaped(self):
        seen = []

        class Cursor:
            def execute(self, sql, params=None):
                seen.append((sql, params))

            def fetchall(self):
                return []

            def fetchone(self):
                return {"total": 0}

        @contextmanager
        def fake():
            yield Cursor()

        with patch("app.transaction", fake):
            response = create_app({"TESTING": True}).test_client().get("/tasks?q=abc%25%27&page=2")
        self.assertEqual(response.status_code, 200)
        sql, params = seen[0]
        self.assertNotIn("abc", sql)
        self.assertEqual(params["pattern"], "%abc\\%'%")
        self.assertEqual(params["offset"], 20)

    def test_database_error_not_exposed(self):
        from psycopg2 import OperationalError

        with patch("app.transaction", side_effect=OperationalError("private-password SQL trace")):
            c = create_app({"TESTING": True}).test_client()
            r = c.get("/tasks")
            self.assertEqual(r.status_code, 503)
            self.assertNotIn(b"private-password", r.data)
            self.assertEqual(c.get("/health/db").status_code, 503)


if __name__ == "__main__":
    unittest.main()
