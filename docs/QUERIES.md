# Queries used by the web pages

[003_query_examples.sql](../sql/003_query_examples.sql) contains the five planned queries and a sixth one for the reporter's private page. [queries.py](../app/queries.py) binds the values through psycopg2. The placeholders in the SQL file require the driver.

| ID | Member | Page | Rows on the fresh demo |
|---|---|---|---:|
| Q01 | Taner | Compare offers for the museum brochure | 3 |
| Q02 | Koray | First agreement summary | 1 |
| Q03 | Süleyman | First page of Find work | 20 |
| Q04 | Erdem | Client dashboard | 9 |
| Q05 | Barış | Open moderation queue | 30 |
| Q06 | Barış | Newcomer's reports and decisions | 2 |

## Why each query is written this way

**Q01.** A freelancer may have several reviews. Averaging them before joining to proposals keeps each bid on one row. A left join also keeps bidders with no reviews. Their count is zero and their average is unknown.

**Q02.** A payment event can come after completion. The query removes payment events before using `ROW_NUMBER()` to pick the latest work event. It counts revisions separately.

**Q03.** The search filters out expired, hidden and unavailable listings. A left join includes tasks with zero pending offers. The page count and the result list use the same filters. Task ID breaks ties when dates or budgets match.

**Q04.** The dashboard combines jobs posted and bids submitted with `UNION ALL`. The freelancer side joins on proposal ID. Joining on task ID alone would give a losing bidder the winner's agreement.

**Q05.** Each open report includes earlier complaints about the same target and the latest action taken against it. Only an active administrator can run this query through the application.

**Q06.** A member sees only reports they filed. A left join keeps open reports visible. A decision followed by a reversal can produce two rows for one report.

## Running the examples

With the app database connection set, use `all` or a number from 1 to 6.

```powershell
.\.venv\Scripts\python.exe scripts/complex_queries.py all
.\.venv\Scripts\python.exe scripts/complex_queries.py 2
```

The [example runner](../scripts/complex_queries.py) picks the accounts and records for each query. The counts above describe a new seed. They change as people use the site.
