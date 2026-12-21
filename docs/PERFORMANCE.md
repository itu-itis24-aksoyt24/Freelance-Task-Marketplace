# Listing and search performance

The NFR-04 target was a 95th percentile below 2,000 ms. The local run on 15 December 2026 met that target for both listing and keyword search. All 3,000 requests succeeded. These timings come from the benchmark run, separate from the final [functional checks](VALIDATION.md) on 20 December.

| Request type | Requests | Median (ms) | p95 (ms) | p99 (ms) | Maximum (ms) |
|---|---:|---:|---:|---:|---:|
| Listing | 1,500 | 26.468 | 116.699 | 144.936 | 171.479 |
| Search | 1,500 | 26.351 | 33.516 | 40.794 | 91.436 |
| Combined | 3,000 | 26.396 | 38.726 | 128.476 | 171.479 |

## What the timer covered

Ten signed-in sessions each requested one page per second for five minutes. Every round included five listing pages and five searches. The search terms were *translate*, *design*, *survey*, *build* and *guide*. Some requests included a budget filter or a different sort order. The database had 1,000 visible open listings and 5,000 proposals.

The timer ran from the local HTTP request until the complete HTML arrived. That includes session checks, connecting to PostgreSQL, running SQL and rendering the template. Login, browser layout and asset downloads were outside the measurement.

The server and database ran on the same Linux virtual machine with 9 visible CPU cores and 9.7 GiB of memory. The environment used Python 3.12.16, Flask 3.1.3, Werkzeug 3.1.9, psycopg2-binary 2.9.13 and PostgreSQL 16.2.

## Check the calculation

The [CSV](evidence/nfr04.csv) contains one row per request. Filter by `group`, sort `elapsed_ms` numerically from smallest to largest and read the 1,425th value out of 1,500. For the combined p95, sort all 3,000 rows together and read the 2,850th value.

## Repeat the run

Use the app login and the original M4 seed. Stop the regular Flask process. The [benchmark script](../scripts/benchmark.py) starts a temporary local server and prompts for the website password. Leave `COOKIE_SECURE` unset on local HTTP.

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --quick
.\.venv\Scripts\python.exe scripts/benchmark.py --csv local-timings.csv
```

The first command runs a ten-second check. The second records the full run. Choose a new filename for each run. If the listing count has changed because of edits or expired deadlines, use a separate fresh database to reproduce the original workload.
