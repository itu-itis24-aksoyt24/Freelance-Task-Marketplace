BEGIN;

INSERT INTO users(user_id,email,password_hash,display_name,is_admin,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,'client@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Deniz Yilmaz',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(2,'freelancer@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Ece Demir',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(3,'other@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Mert Kaya',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(4,'newcomer@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Selin Aydin',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(5,'secondclient@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Arda Can',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(6,'admin@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Demo Moderator',true,CURRENT_TIMESTAMP - INTERVAL '60 days');

INSERT INTO assignments(assignment_id,task_id,proposal_id,agreed_amount,agreed_duration_days,status,payment_status,accepted_at,started_at,completed_at)
OVERRIDING SYSTEM VALUE VALUES
(1,4,6,1100,3,'completed','paid',CURRENT_TIMESTAMP - INTERVAL '15 days',CURRENT_TIMESTAMP - INTERVAL '14 days',CURRENT_TIMESTAMP - INTERVAL '12 days'),
(2,5,8,2300,7,'accepted','pending',CURRENT_TIMESTAMP - INTERVAL '15 days',NULL,NULL);

SELECT setval(pg_get_serial_sequence('users','user_id'), (SELECT MAX(user_id) FROM users));
SELECT setval(pg_get_serial_sequence('categories','category_id'), (SELECT MAX(category_id) FROM categories));
SELECT setval(pg_get_serial_sequence('tasks','task_id'), (SELECT MAX(task_id) FROM tasks));
SELECT setval(pg_get_serial_sequence('proposals','proposal_id'), (SELECT MAX(proposal_id) FROM proposals));
SELECT setval(pg_get_serial_sequence('assignments','assignment_id'), (SELECT MAX(assignment_id) FROM assignments));
SELECT setval(pg_get_serial_sequence('assignment_events','event_id'), (SELECT MAX(event_id) FROM assignment_events));
SELECT setval(pg_get_serial_sequence('profile_entries','entry_id'), (SELECT MAX(entry_id) FROM profile_entries));
SELECT setval(pg_get_serial_sequence('reviews','review_id'), (SELECT MAX(review_id) FROM reviews));
SELECT setval(pg_get_serial_sequence('reports','report_id'), (SELECT MAX(report_id) FROM reports));
SELECT setval(pg_get_serial_sequence('moderation_actions','action_id'), (SELECT MAX(action_id) FROM moderation_actions));

COMMIT;
