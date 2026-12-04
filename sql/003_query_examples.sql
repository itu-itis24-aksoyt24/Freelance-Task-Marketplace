-- Q01 Taner: pending offers on task 1, owned by demo user 1; aggregate reviews first.
SELECT p.proposal_id,p.proposed_amount,p.estimated_days,p.message,u.display_name,
       r.average_rating,COALESCE(r.review_count,0) AS review_count
FROM proposals p JOIN tasks t USING(task_id) JOIN users u ON u.user_id=p.freelancer_id
LEFT JOIN (SELECT reviewee_id,AVG(rating) AS average_rating,COUNT(*) AS review_count
           FROM reviews GROUP BY reviewee_id) r ON r.reviewee_id=u.user_id
WHERE t.task_id=1 AND t.owner_id=1 AND p.status='pending'
ORDER BY p.proposed_amount,p.proposal_id;


-- Q02 Koray: assignment 1, viewed as participant 1; latest workflow event.
WITH latest AS (
 SELECT assignment_id,event_id,event_type,created_at,
        ROW_NUMBER() OVER(PARTITION BY assignment_id ORDER BY event_id DESC) AS rn
 FROM assignment_events WHERE event_type NOT IN ('payment_created','payment_paid','payment_cancelled')),
revisions AS (SELECT assignment_id,COUNT(*) AS revision_count FROM assignment_events
 WHERE event_type='revision' GROUP BY assignment_id)
SELECT a.assignment_id,a.status,a.payment_status,l.event_type,l.created_at,
       COALESCE(r.revision_count,0) AS revision_count
FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
LEFT JOIN latest l ON l.assignment_id=a.assignment_id AND l.rn=1
LEFT JOIN revisions r ON r.assignment_id=a.assignment_id
WHERE a.assignment_id=1 AND 1 IN (t.owner_id,p.freelancer_id);
