# Changes since Milestone 2

The ten original entities are still in use. The main differences concern what happens after the client accepts a bid and how the database records that history.

| Area | Final behavior | Reason |
|---|---|---|
| Payments | The client funds an agreement before work starts. Approval releases the simulated hold. Cancelling a funded job before work starts refunds it. | The agreement needs to distinguish promised funds, held funds and a completed payment. |
| Deadlines | The listing deadline closes bidding and acceptance. Delivery time runs from the start of work. | A freelancer gets the agreed duration even if the client takes several days to select a bid. |
| Changes to a brief | Pending bids block edits. The bid form includes the task version. | A bidder should see the scope they are pricing. |
| Changes to a proposal | Acceptance checks the displayed version against the locked offer. | A client should see the latest price and duration before agreeing. |
| History | Views supply the state labels and the participant responsible for each assignment event. The database stores the moderator who made each decision. | The action code determines a transition. Only the assignment and event type together identify the participant. |
| Database permissions | The schema owner installs and seeds the database. Flask connects as a separate role. | The application only needs a limited set of writes. |

For the current relationships see the [ER diagram](ER_MODEL.md). For the order of operations see [acceptance and payment](DESIGN.md).
