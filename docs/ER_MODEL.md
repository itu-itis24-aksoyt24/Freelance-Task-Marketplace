# Current ER relationships

These relationships apply to the final ten-table implementation. See SCHEMA.md for keys and constraints.

| Parent | Child | Foreign key | Children per parent |
|---|---|---|---|
| users | tasks | owner_id | 0..N |
| categories | tasks | category_id | 0..N |
| users | proposals | freelancer_id | 0..N |
| tasks | proposals | task_id | 0..N |
| tasks | assignments | task_id UNIQUE | 0..1 |
| proposals | assignments | proposal_id + task_id | 0..1 |
| assignments | assignment_events | assignment_id | 2..N* |
| users | assignment_events | actor_id | 0..N |
| assignment_events | assignment_events | related_delivery_id | 0..1 decision |
| users | profile_entries | user_id | 0..N |
| assignments | reviews | assignment_id | 0..2 |
| users | reviews | reviewer_id | 0..N |
| users | reviews | reviewee_id | 0..N |
| users | reports | reporter_id | 0..N |
| users | reports | target_user_id [optional] | 0..N |
| tasks | reports | target_task_id [optional] | 0..N |
| reports | moderation_actions | report_id | 0..N* |
| users | moderation_actions | admin_id | 0..N |

Every non-optional child FK refers to exactly one parent. Report target_user_id and target_task_id are optional individually but exactly one must be populated. Assignment-event related_delivery_id is optional generally and mandatory for revision/completion; it references the same assignment's latest outstanding delivery.

`assignments.proposal_id` is unique and paired with task_id in its composite FK. Each task and proposal can have at most one assignment, including after cancellation.

*The 2..N event minimum is established by the acceptance transaction and deferred consistency checks. Open report = zero actions; resolved = at least one, enforced by the moderation transaction and checked by audits. Reviews have a true maximum of two through the participant trigger and UNIQUE(assignment_id, reviewer_id).

This restores the user-to-event actor relationship shown in submitted M2. No new entities are added. Payment changes affect state values/events, not relationship cardinalities.