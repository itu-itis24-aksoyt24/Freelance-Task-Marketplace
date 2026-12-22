"""NFR-04. Run against the fresh M4 seed on a temporary loopback Flask server."""
import argparse
import csv
import getpass
import logging
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from pathlib import Path
from threading import Barrier, Thread
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener
from urllib.parse import urlencode

from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.db import transaction

SESSIONS = 10
SECONDS = 300
CASES = [
    "", "?q=translate", "?page=2", "?q=design&sort=budget_high",
    "?sort=budget_low", "?q=survey", "?page=50", "?q=build&minimum=1000",
    "?sort=budget_high&page=4", "?q=guide&sort=budget_low",
]


def check_data():
    with transaction() as cur:
        cur.execute("""SELECT current_user AS role, (SELECT count(*) FROM proposals) AS proposals,
                    count(*) AS visible FROM tasks
                    WHERE status='open' AND NOT is_hidden AND deadline>clock_timestamp()""")
        counts = cur.fetchone()
    print(dict(counts))
    if counts["role"] != "querycrew_app" or counts["visible"] != 1000 or counts["proposals"] != 5000:
        raise SystemExit("Use querycrew_app with the unmodified M4 dataset.")


def login(base, number, password):
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    with client.open(base + "/login", timeout=10) as response:
        token = re.search(r'name="_csrf" value="([^"]+)"', response.read().decode()).group(1)
    fields = dict(email=f"member{number+50:03}@example.com", password=password, _csrf=token)
    with client.open(base + "/login", urlencode(fields).encode(), timeout=10) as response:
        if response.url != base + "/dashboard" or b"Sign out" not in response.read():
            raise RuntimeError("Demo login failed.")
    return client


def validate(body, kind):
    count = body.count(b'<article class="listing panel">')
    total = re.search(rb'<strong>([0-9]+) available tasks</strong>', body)
    if not total or b"Sign out" not in body or not 1 <= count <= 20:
        return count, "invalid page"
    matches = int(total.group(1))
    if kind == "listing" and (matches != 1000 or count != 20):
        return count, "listing mismatch"
    if kind == "search" and (matches >= 1000 or count != min(matches, 20)):
        return count, "search mismatch"
    return count, "ok"


def measure(clients, base, seconds):
    # Each client issues one GET per second, all starting on the same clock.
    gate = Barrier(SESSIONS, timeout=15, action=lambda: clock.append(time.perf_counter()))
    clock = []

    def worker(index):
        rows = []
        gate.wait()
        start = clock[0]
        for tick in range(seconds):
            time.sleep(max(0, start + tick - time.perf_counter()))
            query = CASES[(tick + index) % len(CASES)]
            kind = "search" if "q=" in query else "listing"
            before = time.perf_counter()
            if before >= start + seconds:
                break
            try:
                with clients[index].open(base + "/tasks" + query, timeout=10) as response:
                    body = response.read()
                    elapsed = time.perf_counter() - before
                    count, status = validate(body, kind)
                    if response.status != 200 or response.url != base + "/tasks" + query:
                        status = "unexpected response"
            except OSError as error:
                elapsed = time.perf_counter() - before
                count, status = 0, type(error).__name__
            rows.append((tick, index+1, round(before-start, 5), kind, "/tasks"+query,
                         round(elapsed*1000, 3), count, status))
            if index == 0 and tick % 60 == 59:
                print(f"Completed round {tick+1}/{seconds}", flush=True)
        time.sleep(max(0, start + seconds - time.perf_counter()))
        return rows

    with ThreadPoolExecutor(max_workers=SESSIONS) as pool:
        groups = list(pool.map(worker, range(SESSIONS)))
    print(f"Measurement window including drain: {time.perf_counter()-clock[0]:.3f} seconds")
    return sorted(row for group in groups for row in group)


def percentile(values, fraction):
    return sorted(values)[math.ceil(fraction * len(values))-1]


def summarize(rows, seconds):
    errors = sum(row[-1] != "ok" for row in rows)
    passed = not errors and len(rows) == seconds * SESSIONS
    print(f"{len(rows)} responses, {errors} errors")
    for group in ["listing", "search", "combined"]:
        times = [r[5] for r in rows if group == "combined" or r[3] == group]
        if not times:
            return False
        median, p95, p99 = [percentile(times, p) for p in (.5, .95, .99)]
        print(f"{group}: n={len(times)}, median={median}, p95={p95}, p99={p99}, max={max(times)} ms")
        passed = passed and p95 <= 2000
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="10-second rehearsal only")
    parser.add_argument("--csv", type=Path, help="New file for individual timings")
    args = parser.parse_args()
    if args.csv and (args.csv.exists() or not args.csv.parent.is_dir()):
        parser.error("Choose a new CSV filename in an existing folder.")
    check_data()
    password = os.getenv("DEMO_PASSWORD") or getpass.getpass("Seeded website password: ")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    seconds = 10 if args.quick else SECONDS
    with make_server("127.0.0.1", 0, create_app(), threaded=True) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            clients = [login(base, i, password) for i in range(SESSIONS)]
            print(f"Starting {SESSIONS} signed-in sessions for {seconds} seconds.", flush=True)
            rows = measure(clients, base, seconds)
        finally:
            server.shutdown()
    if args.csv:
        with args.csv.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["round", "session", "start_s", "group", "url", "elapsed_ms", "cards", "status"])
            writer.writerows(rows)
    check_data()
    if not summarize(rows, seconds):
        raise SystemExit("Benchmark checks failed.")
    print("Rehearsal only." if args.quick else "NFR-04 performance checks passed.")


if __name__ == "__main__":
    main()
