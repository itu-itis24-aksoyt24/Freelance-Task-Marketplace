import sys, json, argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import transaction
from scripts.demo_refs import demo_users, sample_listing, sample_assignment
from app.queries import run_query


def run(cur, number):
    users = demo_users(cur)
    task = sample_listing(cur, users["client"]) if number == 1 else None
    assignment = sample_assignment(cur, users["client"]) if number == 2 else None
    actor = users["admin" if number == 5 else ("newcomer" if number == 6 else "client")]
    return run_query(cur, number, actor, task_id=task, assignment_id=assignment)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("query", choices=["all", "1", "2", "3", "4", "5", "6"], nargs="?", default="all")
    args = p.parse_args()
    with transaction() as cur:
        for n in range(1, 7) if args.query == "all" else [int(args.query)]:
            rows = run(cur, n)
            print(f"Q{n:02d}: {len(rows)} rows")
            print(json.dumps([dict(r) for r in rows], default=str, indent=2))
