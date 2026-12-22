"""Check measurement rules without requiring a live server or database."""
import unittest

from scripts.benchmark import CASES, SESSIONS, percentile, validate


def page(matches, cards):
    header = f'Sign out <strong>{matches} available tasks</strong>'
    return (header + '<article class="listing panel"></article>' * cards).encode()


class BenchmarkTests(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(percentile(list(range(100, 0, -1)), .95), 95)
        self.assertEqual(percentile([8, 2, 3], .95), 8)

    def test_balanced_round(self):
        self.assertEqual(len(CASES), SESSIONS)
        self.assertEqual(sum("q=" in url for url in CASES), 5)

    def test_page_size_and_session(self):
        self.assertEqual(validate(page(1000, 20), "listing"), (20, "ok"))
        self.assertEqual(validate(page(4, 4), "search"), (4, "ok"))
        for bad in [page(1000, 21), page(1000, 0), page(999, 20), page(1000, 20).replace(b"Sign out", b"Sign in")]:
            self.assertNotEqual(validate(bad, "listing")[1], "ok")
        self.assertNotEqual(validate(page(1000, 20), "search")[1], "ok")
