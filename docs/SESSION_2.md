# Sample data

The full M4 dataset contains **9,730 rows**. We use fictional clients, studios and freelancers so that the demo can show a complete job history without relying on real accounts.

[seed_content.py](../scripts/seed_content.py) supplies names, descriptions, skills and project examples. [seed_m4.py](../scripts/seed_m4.py) uses a fixed random seed of 302 to vary listings and offers. It takes IDs from the inserted rows and builds each agreement's history in chronological order. Dates are relative to the day the seed runs. Each account gets its own salted password hash.

| Table | Rows | What to expect immediately after setup |
|---|---:|---|
| users | 250 | Five administrators and five suspended accounts |
| categories | 10 | Eight active and two inactive |
| tasks | 1,500 | 1,000 public open listings, 20 hidden open listings, 100 drafts, 280 assigned and 100 closed |
| proposals | 5,000 | 300 accepted offers and a mix of pending, withdrawn and rejected offers |
| assignments | 300 | 100 accepted, 60 in progress, 40 submitted, 80 completed and 20 cancelled |
| assignment_events | 1,500 | Work and payment histories, including repeat deliveries and revisions |
| profile_entries | 900 | Three skills and one portfolio link for each of 225 members |
| reviews | 120 | 50 jobs with two reviews, 20 with one and 10 completed jobs without feedback |
| reports | 80 | 40 about accounts and 40 about tasks. 30 are still open. |
| moderation_actions | 70 | 50 initial decisions and 20 reversals |

## Why 300 agreements but only 280 assigned tasks?

Twenty agreements were cancelled before work began. Their listings are closed and their agreements remain in the database. Of those twenty, ten were cancelled before funding and ten were refunded. The other 280 agreements have 60 pending payments, 140 held payments and 80 completed payments.

```sql
SELECT status, payment_status, COUNT(*) AS agreements
FROM assignments
GROUP BY status, payment_status
ORDER BY status, payment_status;
```

The seed checks the expected counts and relationships before committing. Use only `seed_m4.py` for this dataset. The smaller seeds are alternatives for earlier versions. A second run on populated tables stops without replacing the existing data.

The [search benchmark](PERFORMANCE.md) depends on the original number of listings and bids. Run it before changing the sample data. Deadlines can also reduce the visible count over time.
