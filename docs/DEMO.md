# Trying the marketplace

[Start Flask](README.md) and open the site in separate browser profiles. Two private windows in the same browser may share a login. Use the website password printed by `scripts/seed_m4.py` for all the sample accounts.

If you plan to repeat the [benchmark](PERFORMANCE.md), run it before making changes.

## Sample accounts

| Email | Purpose |
|---|---|
| client@example.com | Deniz Yılmaz owns the museum listing, a draft and agreements at different stages. |
| freelancer@example.com | Ece Demir has a pending museum offer and is the chosen freelancer on the example agreements. |
| other@example.com | Mert Kaya submitted a competing museum offer. |
| newcomer@example.com | Selin Aydın can bid on the museum task and can inspect her own reports. |
| admin@example.com | Open the moderation queue, review previous decisions or manage categories. |
| suspended@example.com | Login should fail until a moderator reactivates this fictional account. |

## Read-only rehearsal

The following links assume a fresh database with untouched identity sequences. If the IDs differ, use the dashboard and titles. The client and freelancer accounts above are the two participants in these agreements.

| Page | Expected result |
|---|---|
| [Find work](http://127.0.0.1:5000/tasks) | 1,000 visible open tasks over 50 pages of 20 at seed time. Search, filter and sort. |
| [Museum brochure](http://127.0.0.1:5000/tasks/1) | As the owner, compare three offers. A freelancer sees their own offer or an offer form. |
| [Dashboard](http://127.0.0.1:5000/dashboard) | As the client, nine listings with different next steps. |
| [Agreement 81](http://127.0.0.1:5000/assignments/81) | Accepted, awaiting funding. |
| [Agreement 141](http://127.0.0.1:5000/assignments/141) | Payment held, ready for the freelancer to start. |
| [Agreement 181](http://127.0.0.1:5000/assignments/181) | Work in progress after a revision request. |
| [Agreement 241](http://127.0.0.1:5000/assignments/241) | Delivery submitted, waiting for the client to approve or request another revision. |
| [Agreement 76](http://127.0.0.1:5000/assignments/76) | Completed and paid, with feedback still available. |
| [Agreement 1](http://127.0.0.1:5000/assignments/1) | Completed, paid, with a revision, a second delivery and two reviews. |
| [Agreement 281](http://127.0.0.1:5000/assignments/281) | Cancelled before starting, held funds refunded. |
| [Moderation](http://127.0.0.1:5000/admin/reports) | Admin sees 30 complaints awaiting a decision. A signed-in ordinary user receives HTTP 403. |

## Try a new job

Leave the sample agreements as reference cases. Create a new task for each rehearsal. Browser submissions commit real database changes. The payment itself is simulated.

1. As the **client**, create a draft titled “Translate a ceramics catalogue”. Set a future deadline, select Translation and enter a 1,300 TRY budget. Edit the description, publish it and copy the listing URL.
2. As the **freelancer** and **newcomer**, open that URL in separate sessions and bid 1,100 and 1,000 TRY. Edit the first offer. Reopen the listing as the client to see the updated terms.
3. As the **client**, choose Ece's proposal. The competing offer is rejected. Fund the new agreement. Copy its URL and check that the rejected bidder gets a 404 when trying to open it.
4. As the **freelancer**, start work and send a delivery note. The client requests a revision explaining the change. The freelancer submits a second version. The client approves the latest delivery. Work should read completed and payment paid.
5. Have **both participants** review each other once. Check the reviews and average on the profiles. Add, edit and delete a test skill.
6. As the **newcomer**, report a separate listing. As the **admin**, hide it, confirm that it disappears from public search, then restore it from the original decision. The reporter sees both decisions.
7. Delete a separate unused draft. As an admin, create, rename and remove an unused category. Keep historical agreements, reviews and actions intact.

Run `scripts/check_data.py` after the rehearsal. All 11 audits should pass even though row counts have changed. Never rerun a seed on a populated database. For a clean rehearsal use a separately named fresh database, apply the same schema and permissions and switch the database name in the connection variables.
