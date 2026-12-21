# Flask routes

The application serves HTML through Jinja. The database health check returns JSON. All forms that change data use POST and include a CSRF token. Flask loads the current account from the session on each request. A suspended account loses its session.

The tables below list the 26 application routes. Flask also serves local static files. The access column gives the first check. A signed-in member may still need to own the listing, own the bid or be a participant in the agreement.

## [Public listings and health](../app/__init__.py)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/` | Public | Latest six visible open listings (Q03). |
| GET | `/health/db` | Public | Check the database connection with `SELECT 1`. |
| GET | `/tasks` | Public | Search, filter and sort listings (Q03). |

## [Accounts](../app/routes/auth.py)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET, POST | `/register` | Public | Create a member account and sign in. |
| GET, POST | `/login` | Public | Check credentials and account status. |
| POST | `/logout` | Member | Clear the current session. |

## [Tasks, offers and agreements](../app/routes/market.py)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/dashboard` | Member | Show the current user’s activity (Q04). |
| GET, POST | `/tasks/new` | Member | Create a draft and optionally publish it. |
| GET | `/tasks/<int:task_id>` | Public | Show a listing. The owner can compare pending offers (Q01). |
| GET, POST | `/tasks/<int:task_id>/edit` | Member | Edit an eligible draft or open brief as its owner. |
| POST | `/tasks/<int:task_id>/<action>` | Member | Owner actions include `publish`, `close` and `delete` for an unused draft. |
| POST | `/tasks/<int:task_id>/proposals` | Member | Bid on another member’s task after verifying its version. |
| POST | `/proposals/<int:proposal_id>/<action>` | Member | The bidder can `edit` or `withdraw` a pending bid. |
| POST | `/tasks/<int:task_id>/accept/<int:proposal_id>` | Member | The client accepts the offer version on the comparison page. |
| GET | `/assignments/<int:assignment_id>` | Member | Show the agreement, history and next step to its participants (Q02). |
| POST | `/assignments/<int:assignment_id>/<action>` | Member | Client actions are `fund`, `revise`, `approve` and `cancel`. The freelancer can `start` and `deliver`. |
| POST | `/assignments/<int:assignment_id>/review` | Member | Review the other participant once after completion. |

## [Profiles, reports and administration](../app/routes/community.py)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/profiles/<int:user_id>` | Public | Public profile, entries and received ratings. |
| POST | `/profile` | Member | Change your display name and biography. |
| POST | `/profile/entries` | Member | Add a skill or portfolio link. |
| POST | `/profile/entries/<int:entry_id>/<action>` | Member | Use `edit` or `delete` on your own entry. |
| GET, POST | `/reports` | Member | File a complaint or read your own reports and decisions (Q06). |
| GET | `/admin/reports` | Admin | Open complaints (Q05) and past moderation decisions. |
| POST | `/admin/reports/<int:report_id>` | Admin | Dismiss, hide, restore, suspend or reactivate through the report. |
| GET, POST | `/admin/categories` | Admin | List categories or create a new one. |
| POST | `/admin/categories/<int:category_id>/<action>` | Admin | Use `edit` to rename or deactivate a category and `delete` to remove an unused one. |

## Access details

A public listing link works only for a published, visible task. Owners and administrators can inspect hidden or unpublished tasks. The separate agreement page is private to its two participants, even if the task has been hidden.

A stale form or invalid action for the current work state can return 400. A member who opens the moderation queue receives 403. The application returns 404 for an agreement outside the user's own work, 409 for a database integrity conflict and 503 for a database failure.
