# Conceptual ER diagram

[Open the full-size Chen diagram](images/querycrew-er.svg) to zoom in. Each rectangle represents one entity. Diamonds show relationships, ellipses show attributes and underlines mark primary keys. A double line indicates required participation.

![QueryCrew’s ten entities and their relationships](images/querycrew-er.svg)

## Reading the relationships

The range beside an entity tells how often one instance of that entity can participate. For example, one assignment has two or more events, while each event belongs to exactly one assignment.

| Parent | Related rows per parent | Reference in the child |
|---|---|---|
| User | 0..N tasks as owner | `tasks.owner_id` |
| Category | 0..N tasks | `tasks.category_id` |
| User | 0..N proposals as freelancer | `proposals.freelancer_id` |
| Task | 0..N proposals | `proposals.task_id` |
| Task | 0..1 assignment | `assignments.task_id` |
| Proposal | 0..1 assignment | `assignments.(proposal_id, task_id)` |
| Assignment | 2..N events | `assignment_events.assignment_id` |
| User | 0..N events as participant | `assignment_history.actor_id` in the view |
| Delivery event | 0..1 revision or approval | `assignment_events.(related_delivery_id, assignment_id)` |
| User | 0..N skills or portfolio entries | `profile_entries.user_id` |
| Assignment | 0..2 reviews | `reviews.assignment_id` |
| User | 0..N reviews written | `reviews.reviewer_id` |
| User | 0..N reviews received | `reviews.reviewee_id` |
| User | 0..N reports filed | `reports.reporter_id` |
| User | 0..N reports against the account | `reports.target_user_id` |
| Task | 0..N reports against the listing | `reports.target_task_id` |
| Report | 0..N moderation actions | `moderation_actions.report_id` |
| Administrator | 0..N actions taken | `moderation_actions.admin_id` |

Every report has one target, either a user or a task. Every revision or approval refers to one earlier delivery for the same assignment. Other event types leave that reference empty.

The same user can post tasks and submit proposals on other listings. The task owner and winning bidder determine the two participants in an agreement. [Schema notes](SCHEMA.md) explain how the database enforces these relationships.
