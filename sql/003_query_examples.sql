-- Q01 Taner: owner-only pending proposals; aggregate reviews BEFORE joining.
SELECT p.proposal_id,p.proposed_amount,p.estimated_days,p.message,u.display_name,
       r.average_rating,COALESCE(r.review_count,0) AS review_count
FROM proposals p JOIN tasks t USING(task_id) JOIN users u ON u.user_id=p.freelancer_id
LEFT JOIN (SELECT reviewee_id,AVG(rating) AS average_rating,COUNT(*) AS review_count
           FROM reviews GROUP BY reviewee_id) r ON r.reviewee_id=u.user_id
WHERE t.task_id=%(task_id)s AND t.owner_id=%(user_id)s AND p.status='pending'
ORDER BY p.proposed_amount,p.proposal_id;


-- Q02 Koray: authorized assignment summary and latest workflow event.
WITH latest AS (
    SELECT assignment_id,event_id,event_type,created_at,
        ROW_NUMBER() OVER(PARTITION BY assignment_id ORDER BY event_id DESC) AS rn
    FROM assignment_events WHERE event_type NOT LIKE 'payment_%%'),
revisions AS (SELECT assignment_id,COUNT(*) AS revision_count FROM assignment_events
    WHERE event_type='revision' GROUP BY assignment_id)
SELECT a.assignment_id,a.status,a.payment_status,l.event_type,l.created_at,
       COALESCE(r.revision_count,0) AS revision_count,
       CASE WHEN a.status='accepted' AND a.payment_status='pending' THEN 'Client funding'
            WHEN a.status='accepted' THEN 'Freelancer start'
            WHEN a.status='in_progress' THEN 'Freelancer delivery'
            WHEN a.status='submitted' THEN 'Client review'
            ELSE 'No further work action' END AS next_action
FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
LEFT JOIN latest l ON l.assignment_id=a.assignment_id AND l.rn=1
LEFT JOIN revisions r ON r.assignment_id=a.assignment_id
WHERE a.assignment_id=%(assignment_id)s AND %(user_id)s IN (t.owner_id,p.freelancer_id);
-- For full authorized history: apply the SAME participant predicate when joining
-- assignment_history; order by event_id. A view alone is not access control.


-- Q03 Suleyman: example date sort. Application escapes LIKE wildcards in pattern.
SELECT t.task_id,t.title,t.budget,c.name,COALESCE(p.offer_count,0) AS offer_count
FROM tasks t JOIN categories c USING(category_id)
LEFT JOIN (SELECT task_id,COUNT(*) AS offer_count FROM proposals WHERE status='pending' GROUP BY task_id) p USING(task_id)
WHERE t.status='open' AND NOT t.is_hidden AND t.deadline>clock_timestamp()
    AND (t.title ILIKE %(pattern)s OR t.description ILIKE %(pattern)s)
    AND (%(category_id)s IS NULL OR t.category_id=%(category_id)s)
    AND (%(minimum)s IS NULL OR t.budget>=%(minimum)s)
    AND (%(maximum)s IS NULL OR t.budget<=%(maximum)s)
ORDER BY t.published_at DESC,t.task_id DESC LIMIT 20 OFFSET %(offset)s;
-- search_tasks() in app/queries.py derives its matching COUNT from this SELECT.
-- Budget sort is a fixed alternate SQL string; never accept arbitrary ORDER BY text.

-- Q04 Erdem: rejected bidders do NOT join someone else's assignment.
SELECT 'client' AS activity_role,t.task_id,t.title,NULL::bigint AS proposal_id,
       a.assignment_id,a.status AS assignment_status,a.payment_status
FROM tasks t LEFT JOIN assignments a USING(task_id) WHERE t.owner_id=1
UNION ALL
SELECT 'freelancer',t.task_id,t.title,p.proposal_id,a.assignment_id,a.status,a.payment_status
FROM proposals p JOIN tasks t USING(task_id)
LEFT JOIN assignments a ON a.proposal_id=p.proposal_id
WHERE p.freelancer_id=1;

-- Q05 Baris: moderator report queue. Run locally as the trusted demo operator.
-- A future web route must enforce active-administrator authorization.
SELECT r.report_id,r.reason,r.reporter_id,r.target_user_id,r.target_task_id,
 (SELECT COUNT(*) FROM reports older WHERE older.report_id<r.report_id AND
  ((r.target_user_id IS NOT NULL AND older.target_user_id=r.target_user_id) OR
   (r.target_task_id IS NOT NULL AND older.target_task_id=r.target_task_id))) AS earlier_reports,
 (SELECT m.action_type FROM moderation_actions m JOIN reports r2 USING(report_id)
  WHERE (r.target_user_id IS NOT NULL AND r2.target_user_id=r.target_user_id) OR
        (r.target_task_id IS NOT NULL AND r2.target_task_id=r.target_task_id)
  ORDER BY m.action_id DESC LIMIT 1) AS latest_target_action
FROM reports r WHERE r.status='open' ORDER BY r.created_at,r.report_id;
