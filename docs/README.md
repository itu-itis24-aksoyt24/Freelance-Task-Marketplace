# QueryCrew

Clients post tasks and choose among offers from freelancers. The same account can hire someone for one task and bid on another. The marketplace charges no fees. The payment flow uses simulated amounts in TRY.

## Running locally

Use Python 3.12 or 3.13 and PostgreSQL 16. Run the PowerShell commands from the repository root, beside `requirements.txt`. If the current database is already set up, go straight to **Start Flask**.

### First installation

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$psql = "C:\Program Files\PostgreSQL\16\bin\psql.exe"
& $psql -h localhost -p 5432 -U postgres -d postgres
```

At the PostgreSQL prompt, create any missing roles. Skip both lines for a role that already exists. Use separate passwords for the owner and the application. Choose unused database names and use those same names in the commands below.

```sql
CREATE ROLE querycrew_dev LOGIN;
\password querycrew_dev
CREATE ROLE querycrew_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
\password querycrew_app
CREATE DATABASE querycrew_m4 OWNER querycrew_dev;
CREATE DATABASE querycrew_m4_test OWNER querycrew_dev;
\q
```

Back in PowerShell, run these commands one at a time. Stop if one fails. The owner creates the tables and loads the sample data once. Keep the website password printed by the seed script for the [demo accounts](DEMO.md).

```powershell
$env:DATABASE_URL = "host=localhost port=5432 dbname=querycrew_m4 user=querycrew_dev"
$env:PGPASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Owner password' -AsSecureString)).Password
.\.venv\Scripts\python.exe scripts/init_db.py
.\.venv\Scripts\python.exe scripts/seed_m4.py
& $psql -h localhost -p 5432 -U querycrew_dev -d querycrew_m4 -v ON_ERROR_STOP=1 -f .\sql\005_runtime_permissions.sql
```

Use a fresh database if you have an older M3 or M4 installation. The current schema derives the participant in `assignment_history`. Running the initializer on an existing database will not upgrade it.

### Start Flask

Use the restricted PostgreSQL login for this step. Repeat this block when you open a new terminal. Generating a new secret signs out previous browser sessions.

```powershell
$env:DATABASE_URL = "host=localhost port=5432 dbname=querycrew_m4 user=querycrew_app"
$env:PGPASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'App database password' -AsSecureString)).Password
$env:SECRET_KEY = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe scripts/check_permissions.py
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open [QueryCrew](http://127.0.0.1:5000/) in a browser. The [database check](http://127.0.0.1:5000/health/db) should return `{"database":"connected"}`. Use the website password to sign in. Press Ctrl+C in PowerShell to stop Flask.

## Documentation

| Topic | Where to look |
|---|---|
| A task from the first offer to both reviews | [Demo accounts and walkthrough](DEMO.md) |
| Tables and relationships | [Connected ER diagram](ER_MODEL.md) and [schema notes](SCHEMA.md) |
| Business rules | [Assignments and payments](DESIGN.md) and [changes since M2](CHANGES_FROM_M2.md) |
| Implementation | [Source files](FILE_MAP.md), [Flask routes](ROUTES.md) and [functional requirements](IMPLEMENTATION.md) |
| Team responsibilities | [CRUD operations](SESSION_1.md) and [complex queries](QUERIES.md) |
| Sample data | [How the seed works](SESSION_2.md) |
| Verification | [Test results](VALIDATION.md) and [search performance](PERFORMANCE.md) |
