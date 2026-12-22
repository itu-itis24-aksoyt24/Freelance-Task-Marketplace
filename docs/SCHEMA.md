# PostgreSQL schema

The [table definitions and indexes](../sql/001_schema.sql) and [views and triggers](../sql/002_history_and_guards.sql) are installed together by [init_db.py](../scripts/init_db.py). The [runtime grants](../sql/005_runtime_permissions.sql) apply after seeding. All ten tables have a generated bigint primary key.

| Table | Primary key | What one row represents |
|---|---|---|
| users | user_id | One account. Email is unique and stored in lowercase. |
| categories | category_id | One service category. Names are unique ignoring case. |
| tasks | task_id | A listing with one owner, one category, a positive budget and a deadline. |
| proposals | proposal_id | One offer per task and freelancer, including withdrawn offers. |
| assignments | assignment_id | One accepted proposal with a fixed price and duration. Both task ID and proposal ID are unique. |
| assignment_events | event_id | One work or payment event. A revision or approval references an earlier delivery. |
| profile_entries | entry_id | A skill or a portfolio link. Labels are unique per user and entry type ignoring case. |
| reviews | review_id | A participant's rating and comment for the other participant after completion. |
| reports | report_id | A complaint about one listing or one account. |
| moderation_actions | action_id | An administrator's decision on a report, including the reason and time. |

## Why the assignment has two references

A valid task ID and a valid proposal ID could still refer to different jobs. The composite foreign key on `(proposal_id, task_id)` requires the pair to exist in the same proposal. A partial unique index also allows only one accepted offer per task.

Some rules involve several rows. For example, accepting an offer creates an assignment before the service inserts its first two events. Deferred triggers check the finished transaction at commit. If one of those events is missing, PostgreSQL rolls back the operation.

## Reading the history

The base table stores the event code once. The `event_transitions` view maps each code to a state change. The `assignment_history` view adds those states and derives the actor from the participants. The selected freelancer starts and delivers the work. The client is responsible for the remaining events, including the simulated release on approval.

For example, run this in pgAdmin on a fresh sample database.

```sql
SELECT event_id, event_type, actor_id, old_state, new_state, related_delivery_id
FROM assignment_history
WHERE assignment_id = 1
ORDER BY event_id;
```

The revision points to the first delivery. Completion points to the replacement. The last row records the payment release, so a query for the latest **work** event has to exclude payment events.

The `moderation_history` view adds the report target and the state change for each decision. The administrator ID stays in `moderation_actions` because several administrators can take the same action.

## What can change

- An accepted assignment keeps the same participants, price and duration.
- A delivery can receive one decision. The composite reference keeps the decision and its delivery in the same assignment.
- Only the two participants can review completed work. The unique pair `(assignment_id, reviewer_id)` allows each person to review once.
- Events, reviews and moderation decisions are append-only. Restoring a hidden task adds a new decision.

Use `scripts/inspect_db.py` to list the actual row counts, constraint definitions and indexes of the connected database.
