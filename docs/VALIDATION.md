# Verification results

The 20 December 2026 run used a fresh PostgreSQL 16.2 database and Python 3.12.16. The application connected as `querycrew_app`. The tests used a separate database.

| Check | Recorded result |
|---|---|
| [Python test suite](evidence/unittest.txt) | 95 tests passed with no skips. |
| [Installation and SQL checks](evidence/database.txt) | 9,730 seeded rows, correct app permissions and 11 passing data audits. The SQL constraint fixture passed and rolled back. |
| [Work and payment rules](evidence/states.txt) | Of 210 combinations of role, state and action, 7 succeeded and 203 left the data unchanged. |
| [Concurrent requests](evidence/concurrency.txt) | Exactly one request succeeded in each of 150 pairs. These included 30 simultaneous attempts to edit a brief and submit a bid. |
| [Interrupted writes](evidence/rollback.txt) | All 14 forced failures returned HTTP 503 and left all ten tables unchanged. Each retry succeeded. |
| [Browser walkthrough](evidence/browser.txt) | Chromium completed the two-bid workflow, three deliveries, two revisions, payment release, reviews, moderation and both cancellation paths. All 146 layout checks passed. |

The browser, concurrent request, state and forced failure checks ran separately from the 95 Python tests. The linked text files contain the recorded output. The [performance measurements](PERFORMANCE.md) come from a separate run on 15 December.

## Running the Python tests

Use a PowerShell window at the project root and a disposable test database owned by `querycrew_dev`. The database tests create their own temporary schemas. Without `TEST_DATABASE_URL`, some tests will be skipped.

```powershell
$env:TEST_DATABASE_URL = "host=localhost port=5432 dbname=querycrew_m4_test user=querycrew_dev"
$env:PGPASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Owner password' -AsSecureString)).Password
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For the standalone [SQL fixture](../tests/schema_checks.sql), use a separate empty test database with only SQL files 001 and 002 installed. The fixture rolls back its example rows.

## Checking the demo database

Use the app credentials from [Start Flask](README.md#start-flask). If you just ran the tests, switch back to the app password first.

```powershell
.\.venv\Scripts\python.exe scripts/check_permissions.py
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe scripts/inspect_db.py
.\.venv\Scripts\python.exe scripts/complex_queries.py all
```

For a quick check of each payment outcome, run the commands below without `--commit`. They roll back the example rows. Identity counters may advance.

```powershell
.\.venv\Scripts\python.exe scripts/workflow_demo.py complete
.\.venv\Scripts\python.exe scripts/workflow_demo.py cancel-unfunded
.\.venv\Scripts\python.exe scripts/workflow_demo.py refund
```
