-- Q01 Taner: pending offers on task 1, owned by demo user 1; aggregate reviews first.
SELECT p.proposal_id,p.proposed_amount,p.estimated_days,p.message,u.display_name,
       r.average_rating,COALESCE(r.review_count,0) AS review_count
FROM proposals p JOIN tasks t USING(task_id) JOIN users u ON u.user_id=p.freelancer_id
LEFT JOIN (SELECT reviewee_id,AVG(rating) AS average_rating,COUNT(*) AS review_count
           FROM reviews GROUP BY reviewee_id) r ON r.reviewee_id=u.user_id
WHERE t.task_id=1 AND t.owner_id=1 AND p.status='pending'
ORDER BY p.proposed_amount,p.proposal_id;
