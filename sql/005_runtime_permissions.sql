-- Run as the database owner after setup. Use a separate, non-owner login for Flask.
BEGIN;
GRANT USAGE ON SCHEMA public TO querycrew_app;
GRANT SELECT ON users, categories, tasks, proposals, assignments, assignment_events,
    profile_entries, reviews, reports, moderation_actions, event_transitions,
    assignment_history, moderation_history TO querycrew_app;

-- Neither a public registration nor an account edit can grant administrator rights.
GRANT INSERT (email,password_hash,display_name),
      UPDATE (display_name,biography,account_status) ON users TO querycrew_app;
GRANT INSERT (name), UPDATE (name,is_active), DELETE ON categories TO querycrew_app;
GRANT INSERT (owner_id,category_id,title,description,budget,deadline),
      UPDATE (category_id,title,description,budget,deadline,status,is_hidden,published_at,updated_at),
      DELETE ON tasks TO querycrew_app;
GRANT INSERT (task_id,freelancer_id,proposed_amount,message,estimated_days),
      UPDATE (proposed_amount,message,estimated_days,status,updated_at) ON proposals TO querycrew_app;
GRANT INSERT (task_id,proposal_id,agreed_amount,agreed_duration_days),
      UPDATE (status,payment_status,started_at,completed_at,cancelled_at) ON assignments TO querycrew_app;
GRANT INSERT (user_id,entry_type,label,url), UPDATE (entry_type,label,url),
      DELETE ON profile_entries TO querycrew_app;
GRANT INSERT (reporter_id,target_user_id,target_task_id,reason), UPDATE (status) ON reports TO querycrew_app;
GRANT INSERT (assignment_id,actor_id,event_type,note,delivery_url,related_delivery_id,created_at)
      ON assignment_events TO querycrew_app;
GRANT INSERT (assignment_id,reviewer_id,reviewee_id,rating,review_text) ON reviews TO querycrew_app;
GRANT INSERT (report_id,admin_id,action_type,reason) ON moderation_actions TO querycrew_app;
COMMIT;
