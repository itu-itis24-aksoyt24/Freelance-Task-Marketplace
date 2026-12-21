# Backend responsibilities and CRUD operations

| Member | Assigned tables | Main operations |
|---|---|---|
| Taner Aksoy | users, assignments | Register, edit a profile, compare offers, accept a proposal and manage funding or cancellation. |
| Koray Tiryaki | proposals, assignment_events | Submit, edit or withdraw an offer. Record starts, deliveries and revisions. Read the agreement timeline. |
| Süleyman Kurt | tasks, categories | Create and edit listings, publish or close them, search for work and manage categories. |
| Erdem Özseven | profile_entries, reviews | Manage skills and portfolio links, leave feedback and show ratings and dashboard activity. |
| Barış Özgenç | reports, moderation_actions | File and track a report, review complaints, record a decision or reverse an earlier action. |

## When we delete a row

A client can delete an unused draft. An administrator can delete an unreferenced category. A member can remove their own profile entry. These are the three places where the application uses SQL `DELETE`.

Other actions leave a record. Withdrawing an offer changes its status to `withdrawn`, so the same freelancer cannot bid a second time. Cancelling an assignment records what happened to its payment. A moderator who restores a listing adds a new decision linked to the original report.

## Trying one operation at a time

From the repository root with the application database login configured, run one of the [member examples](../scripts/member_demo.py).

```powershell
.\.venv\Scripts\python.exe scripts/member_demo.py taner
.\.venv\Scripts\python.exe scripts/member_demo.py koray
.\.venv\Scripts\python.exe scripts/member_demo.py suleyman
.\.venv\Scripts\python.exe scripts/member_demo.py erdem
.\.venv\Scripts\python.exe scripts/member_demo.py baris
```

The examples roll back by default. PostgreSQL may still advance identity counters. Use the [browser walkthrough](DEMO.md) to see how several operations fit together.
