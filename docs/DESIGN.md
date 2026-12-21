# From a proposal to an assignment

Suppose a client posts a task with a budget of 1,300 TRY. Two freelancers offer to do it for 1,000 and 1,100 TRY. Both offers appear on the comparison page. If the client chooses the second freelancer, the agreement is for **1,100 TRY**. The original budget stays on the listing.

## What happens when the client accepts

The form sends the offer version the client saw. The [route](../app/routes/market.py) takes the client ID from the session and passes it to [accept_proposal](../app/services/acceptance.py).

1. Check that the offer belongs to this task. Lock both accounts in user ID order and check that both are active.
2. Lock the task. Check the owner, visibility, deadline and whether someone has already accepted an offer.
3. Lock the selected offer. Check that it is still pending and that its timestamp matches the version displayed to the client.
4. Copy the price and duration from the locked row into a new assignment. Accept that offer, reject the other pending offers and mark the listing as assigned.
5. Record `accepted` and `payment_created`. Commit the changes together.

If the freelancer edited the price while the page was open, the client has to reload and confirm the new terms. The opposite case matters too. A bidder who opened an earlier version of the brief must reload after an edit. Once a bid is pending, the owner cannot edit the brief.

## Work and payment

Each assignment covers one agreed amount. The following table shows the result of each action in [workflow.py](../app/services/workflow.py).

| Action | Who | Work status | Payment status | Event records |
|---|---|---|---|---|
| Accept an offer | Client | accepted | pending | accepted, payment_created |
| Fund the agreement | Client | accepted | held | payment_held |
| Start work | Freelancer | in_progress | held | started |
| Submit a delivery | Freelancer | submitted | held | delivery |
| Request a revision | Client | in_progress | held | revision |
| Approve the delivery | Client | completed | paid | completed, payment_paid |
| Cancel before funding | Client | cancelled | cancelled | cancelled, payment_cancelled |
| Cancel after funding but before work starts | Client | cancelled | refunded | cancelled, payment_refunded |

The freelancer can deliver a note, a link or both. A revision needs a reason. Each revision or approval refers to the latest unanswered delivery. A revision keeps the payment on hold and allows another delivery.

Approval completes the work and releases the full amount in the same transaction. Cancellation closes the listing. To hire someone else after cancellation, the client posts a new task. All payment events are local simulations.

## Which deadline applies?

The task deadline is the last time someone can bid or accept an offer. The delivery clock starts when the freelancer starts work. A three-day agreement started on Monday at 10:00 UTC is due on Thursday at 10:00 UTC. A revision leaves that time unchanged. Late work can still be delivered.

## Who can see the agreement?

Only its two participants can open the agreement. Hiding the public listing leaves that access in place. A rejected bidder sees the outcome on their dashboard but gets a 404 for the private agreement. An administrator has no special access to other people's agreements.
