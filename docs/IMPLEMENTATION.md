# Functional requirements

Paths below are relative to [app](../app/). The [query guide](QUERIES.md) describes the six numbered queries.

| FR | Feature | Files and responsibility |
|---|---|---|
| FR-01 | Register, sign in and sign out. Check account status on each request. | routes/auth.py, security.py · Taner |
| FR-02 | Compare pending bids and select one freelancer. | routes/market.py, services/acceptance.py, Q01 · Taner |
| FR-03 | Fund an agreement, release payment or refund a hold. | services/workflow.py, templates/assignment.html · Taner |
| FR-04 | Submit, edit or withdraw a pending offer. | members/koray.py, services/features.py, routes/market.py · Koray |
| FR-05 | Start work or cancel the agreement before work starts. | services/workflow.py · Koray with Taner |
| FR-06 | Submit work, request a revision, approve a delivery and view the timeline. | services/workflow.py, Q02, templates/assignment.html · Koray |
| FR-07 | Create, edit, publish and close listings. Delete unused drafts. | members/suleyman.py, services/features.py · Süleyman |
| FR-08 | Search by text, category and budget. Sort and page through results. | queries.py, Q03, templates/tasks.html · Süleyman |
| FR-09 | Create and edit categories, deactivate them or delete unused ones. | routes/community.py, services/features.py · Süleyman |
| FR-10 | Edit a public profile and manage skills and portfolio links. | routes/community.py, services/features.py · Erdem |
| FR-11 | Review completed work and show average ratings. | services/features.py, templates/profile.html, templates/assignment.html · Erdem |
| FR-12 | See posted tasks, submitted offers and the next action for each job. | Q04, templates/dashboard.html · Erdem |
| FR-13 | File a report and follow its outcome privately. | members/baris.py, Q06, routes/community.py · Barış |
| FR-14 | Hide or restore a listing and keep both decisions on record. | Q05, services/features.py · Barış |
| FR-15 | Suspend or reactivate an account and revoke suspended sessions. | security.py, services/features.py · Barış |
