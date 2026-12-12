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