# Where the code lives

To follow one request, start with a client choosing a freelancer. The form in [task_detail.html](../app/templates/task_detail.html) sends the selected proposal and its version to [market.py](../app/routes/market.py). The route reads the signed-in user and calls [acceptance.py](../app/services/acceptance.py). The service opens a transaction, saves the agreement and calls [history.py](../app/services/history.py) twice. The client then lands on the new agreement page.

## Flask

| File | Responsibility |
|---|---|
| [app/__init__.py](../app/__init__.py) | Application factory, blueprint registration, home page, search, database health and error pages |
| [app/db.py](../app/db.py) | Connection and cursor lifetime, UTC timestamps, transaction commit and rollback |
| [app/security.py](../app/security.py) | Current account, session checks, CSRF tokens and access decorators |
| [app/routes/auth.py](../app/routes/auth.py) | Registration, sign-in and sign-out |
| [app/routes/market.py](../app/routes/market.py) | Dashboard, listings, offers, agreements and reviews |
| [app/routes/community.py](../app/routes/community.py) | Profiles, reports, moderation and categories |
| [app/members](../app/members/) | SQL operations grouped by team member and shared validation in `common.py` |
| [app/services/workflow.py](../app/services/workflow.py) | Funding, starting work, deliveries, revisions, completion and cancellation |
| [app/services/features.py](../app/services/features.py) | Listing edits, proposal changes, profile entries, reviews, categories and moderation |
| [app/queries.py](../app/queries.py) | Query parameters, permission checks, search sorting and pagination |
| [app/templates](../app/templates/) and [app/static](../app/static/) | Jinja pages, styles, browser interactions, local artwork and fonts |

## PostgreSQL

| File | When it runs |
|---|---|
| [001_schema.sql](../sql/001_schema.sql) | Setup creates the ten tables, constraints and indexes. |
| [002_history_and_guards.sql](../sql/002_history_and_guards.sql) | Setup adds three views, trigger functions and integrity checks. |
| [003_query_examples.sql](../sql/003_query_examples.sql) | Flask and the command-line runner read these six parameterized queries. |
| [004_data_audit.sql](../sql/004_data_audit.sql) | The data check runs eleven queries to find inconsistent records. |
| [005_runtime_permissions.sql](../sql/005_runtime_permissions.sql) | The database owner grants the application role its permissions. |

## Scripts and tests

[init_db.py](../scripts/init_db.py) installs the schema. [seed_m4.py](../scripts/seed_m4.py) loads the full dataset using [seed_content.py](../scripts/seed_content.py). It imports the table list from [seed_demo.py](../scripts/seed_demo.py), so keep that file even if you only run the M4 seed.

[inspect_db.py](../scripts/inspect_db.py) prints the live schema. [check_data.py](../scripts/check_data.py) and [check_permissions.py](../scripts/check_permissions.py) check consistency and runtime permissions.

[member_demo.py](../scripts/member_demo.py), [workflow_demo.py](../scripts/workflow_demo.py) and [complex_queries.py](../scripts/complex_queries.py) run examples from the terminal. The [tests](../tests/) use a separate database. [benchmark.py](../scripts/benchmark.py) measures search and listing response times.
