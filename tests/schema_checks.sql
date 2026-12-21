-- Run after 001/002 in a disposable foundation database. Fixtures roll back.
BEGIN;

CREATE FUNCTION pg_temp.expect_integrity_failure(command text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    BEGIN EXECUTE command;
    EXCEPTION WHEN integrity_constraint_violation THEN RETURN; END;
    RAISE EXCEPTION 'Expected integrity rejection: %',command;
END $$;
DO $$
DECLARE c bigint; w bigint; outsider bigint; cat bigint; t bigint; p bigint; a bigint; d bigint; r bigint;
BEGIN
    INSERT INTO users(email,password_hash,display_name) VALUES('check-client@example.com','test','Client') RETURNING user_id INTO c;
    INSERT INTO users(email,password_hash,display_name) VALUES('check-worker@example.com','test','Worker') RETURNING user_id INTO w;
    INSERT INTO users(email,password_hash,display_name) VALUES('check-other@example.com','test','Other') RETURNING user_id INTO outsider;
    INSERT INTO categories(name) VALUES('Foundation constraint check') RETURNING category_id INTO cat;
    INSERT INTO tasks(owner_id,category_id,title,description,budget,deadline,status,published_at)
    VALUES(c,cat,'Task','Brief',100,clock_timestamp()+interval '7 days','open',clock_timestamp()) RETURNING task_id INTO t;
    INSERT INTO proposals(task_id,freelancer_id,proposed_amount,message,estimated_days)
    VALUES(t,w,90,'Offer',2) RETURNING proposal_id INTO p;
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE tasks SET budget=-1 WHERE task_id=%s',t));
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE tasks SET budget=''NaN'' WHERE task_id=%s',t));
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO proposals(task_id,freelancer_id,proposed_amount,message,estimated_days) VALUES(%s,%s,90,''Duplicate'',2)',t,w));
    INSERT INTO assignments(task_id,proposal_id,agreed_amount,agreed_duration_days) VALUES(t,p,90,2) RETURNING assignment_id INTO a;
    UPDATE proposals SET status='accepted' WHERE proposal_id=p;
    UPDATE tasks SET status='assigned' WHERE task_id=t;
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state)
    VALUES(a,c,'accepted',NULL,'accepted'),(a,c,'payment_created',NULL,'pending');
    ASSERT (SELECT count(*)=2 FROM assignment_history WHERE assignment_id=a AND actor_id=c),'Stored initial actor';
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE assignments SET agreed_amount=99 WHERE assignment_id=%s',a));
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE tasks SET title=''Changed'' WHERE task_id=%s',t));
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE assignments SET status=''in_progress'',started_at=clock_timestamp() WHERE assignment_id=%s',a));
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE assignments SET payment_status=''paid'' WHERE assignment_id=%s',a));
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,5,''Premature'')',a,c,w));
    UPDATE assignments SET payment_status='held' WHERE assignment_id=a;
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state) VALUES(%s,%s,''payment_held'',''pending'',''held'')',a,w));
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state) VALUES(a,c,'payment_held','pending','held');
    UPDATE assignments SET status='in_progress',started_at=clock_timestamp() WHERE assignment_id=a;
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state) VALUES(a,w,'started','accepted','in_progress');
    UPDATE assignments SET status='submitted' WHERE assignment_id=a;
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state,note)
    VALUES(a,w,'delivery','in_progress','submitted','Final deliverable') RETURNING event_id INTO d;
    UPDATE assignments SET status='completed',payment_status='paid',completed_at=clock_timestamp() WHERE assignment_id=a;
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state,related_delivery_id)
    VALUES(a,c,'completed','submitted','completed',d);
    INSERT INTO assignment_events(assignment_id,actor_id,event_type,old_state,new_state) VALUES(a,c,'payment_paid','held','paid');
    PERFORM pg_temp.expect_integrity_failure(format('UPDATE assignments SET payment_status=''held'' WHERE assignment_id=%s',a));
    PERFORM pg_temp.expect_integrity_failure(format('DELETE FROM assignment_events WHERE assignment_id=%s',a));
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,5,''Outsider'')',a,outsider,w));
    INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(a,c,w,5,'Good work'),(a,w,c,4,'Clear brief');
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO reviews(assignment_id,reviewer_id,reviewee_id,rating,review_text) VALUES(%s,%s,%s,5,''Duplicate'')',a,c,w));
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO reports(reporter_id,reason) VALUES(%s,''Missing target'')',c));
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO reports(reporter_id,target_user_id,target_task_id,reason) VALUES(%s,%s,%s,''Two targets'')',c,w,t));
    INSERT INTO reports(reporter_id,target_task_id,reason) VALUES(c,t,'Complaint') RETURNING report_id INTO r;
    PERFORM pg_temp.expect_integrity_failure(format('INSERT INTO moderation_actions(report_id,admin_id,action_type,old_state,new_state,reason) VALUES(%s,%s,''hide'',NULL,''hidden'',''Missing state'')',r,outsider));
    ASSERT (SELECT old_state='held' AND new_state='paid' FROM assignment_history
        WHERE assignment_id=a AND event_type='payment_paid'),'Payment transition';
    SET CONSTRAINTS ALL IMMEDIATE;
    RAISE NOTICE 'PASS: keys, payment matrix, transitions, actor/history guards and participant reviews';
END $$;
SELECT 'PASS: constraint checks completed; fixture will be rolled back' AS result;
ROLLBACK;
