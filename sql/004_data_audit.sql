-- A: self bids.
SELECT p.proposal_id FROM proposals p JOIN tasks t USING(task_id) WHERE p.freelancer_id=t.owner_id;
-- B: agreement terms, selected offer and task state must agree.
SELECT a.assignment_id FROM assignments a JOIN proposals p ON p.proposal_id=a.proposal_id
JOIN tasks t ON t.task_id=a.task_id WHERE p.status<>'accepted' OR t.status<>CASE WHEN a.status='cancelled' THEN 'closed' ELSE 'assigned' END
OR a.agreed_amount<>p.proposed_amount OR a.agreed_duration_days<>p.estimated_days;
-- C: both initial history records are required.
SELECT a.assignment_id FROM assignments a LEFT JOIN assignment_events e USING(assignment_id)
GROUP BY a.assignment_id HAVING count(*) FILTER(WHERE e.event_type='accepted')<>1
OR count(*) FILTER(WHERE e.event_type='payment_created')<>1;
-- D: latest workflow/payment event must agree with the stored state.
SELECT a.assignment_id FROM assignments a
LEFT JOIN LATERAL (SELECT new_state FROM assignment_history h WHERE h.assignment_id=a.assignment_id
    AND h.event_type NOT LIKE 'payment_%' ORDER BY event_id DESC LIMIT 1) w ON TRUE
LEFT JOIN LATERAL (SELECT new_state FROM assignment_history h WHERE h.assignment_id=a.assignment_id
    AND h.event_type LIKE 'payment_%' ORDER BY event_id DESC LIMIT 1) p ON TRUE
WHERE a.status IS DISTINCT FROM w.new_state OR a.payment_status IS DISTINCT FROM p.new_state;
-- E: decisions reference actual deliveries in the same agreement.
SELECT e.event_id FROM assignment_events e JOIN assignment_events d ON d.event_id=e.related_delivery_id
WHERE d.event_type<>'delivery' OR d.assignment_id<>e.assignment_id OR d.created_at>e.created_at;
-- F: reviews only by the two completed-agreement participants, about each other.
SELECT r.review_id FROM reviews r JOIN assignments a USING(assignment_id)
JOIN tasks t ON t.task_id=a.task_id JOIN proposals p ON p.proposal_id=a.proposal_id
WHERE a.status<>'completed' OR NOT ((r.reviewer_id=t.owner_id AND r.reviewee_id=p.freelancer_id)
OR (r.reviewer_id=p.freelancer_id AND r.reviewee_id=t.owner_id)) OR r.created_at<a.completed_at;
-- G: resolved reports have decisions; open reports have none.
SELECT r.report_id FROM reports r LEFT JOIN moderation_actions m USING(report_id)
GROUP BY r.report_id HAVING (r.status='resolved' AND count(m.action_id)=0)
OR (r.status='open' AND count(m.action_id)>0);
-- H: moderation action kind matches target kind and has an administrator.
SELECT m.action_id FROM moderation_actions m JOIN reports r USING(report_id) JOIN users u ON u.user_id=m.admin_id
WHERE NOT u.is_admin OR (m.action_type IN ('hide','restore') AND r.target_task_id IS NULL)
OR (m.action_type IN ('suspend','reactivate') AND r.target_user_id IS NULL) OR m.created_at<r.created_at;

-- I: event sequence uses legal transitions (workflow and payment are independent).
WITH stream AS (SELECT *,lag(new_state) OVER(PARTITION BY assignment_id,(event_type LIKE 'payment_%') ORDER BY event_id) AS previous
FROM assignment_history)
SELECT event_id FROM stream WHERE old_state IS DISTINCT FROM previous;
-- J: chronology follows the stream order.
WITH stream AS (SELECT *,lag(created_at) OVER(PARTITION BY assignment_id ORDER BY event_id) AS previous_time FROM assignment_events)
SELECT event_id FROM stream WHERE created_at<previous_time;
-- K: selected proposals must have an agreement; assigned tasks must have one.
SELECT p.proposal_id AS invalid_id FROM proposals p LEFT JOIN assignments a ON a.proposal_id=p.proposal_id
WHERE p.status='accepted' AND a.assignment_id IS NULL
UNION ALL SELECT t.task_id FROM tasks t LEFT JOIN assignments a USING(task_id) WHERE t.status='assigned' AND a.assignment_id IS NULL;
