BEGIN;

INSERT INTO users(user_id,email,password_hash,display_name,is_admin,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,'client@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Deniz Yilmaz',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(2,'freelancer@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Ece Demir',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(3,'other@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Mert Kaya',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(4,'newcomer@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Selin Aydin',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(5,'secondclient@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Arda Can',false,CURRENT_TIMESTAMP - INTERVAL '60 days'),
(6,'admin@example.com','pbkdf2:sha256:600000$querycrewfixture$ca465600b659a37061b7fc45ebb91e10874b4bcf62cbb192870da38a5ab19310','Demo Moderator',true,CURRENT_TIMESTAMP - INTERVAL '60 days');

INSERT INTO categories(category_id,name) OVERRIDING SYSTEM VALUE VALUES
(1,'Translation'), (2,'Web Development'), (3,'Data Analysis');

INSERT INTO tasks(task_id,owner_id,category_id,title,description,budget,deadline,status,
                  is_hidden,created_at,published_at,updated_at)
OVERRIDING SYSTEM VALUE VALUES
(1,1,1,'Translate a museum brochure','Translate a two-page brochure into English.',1000,CURRENT_TIMESTAMP + INTERVAL '30 days','open',false,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '19 days',CURRENT_TIMESTAMP),
(2,1,2,'Build a bakery landing page','Create a simple page with opening hours and menu.',2000,CURRENT_TIMESTAMP + INTERVAL '30 days','open',false,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP),
(3,3,3,'Summarize a survey','Prepare a short summary of anonymized responses.',1500,CURRENT_TIMESTAMP + INTERVAL '30 days','open',false,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '17 days',CURRENT_TIMESTAMP),
(4,1,1,'Localize a restaurant menu','Translate menu items and allergy notes.',1200,CURRENT_TIMESTAMP + INTERVAL '30 days','assigned',false,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '19 days',CURRENT_TIMESTAMP),
(5,1,2,'Create a tutoring website','Prepare an introductory tutoring website.',2500,CURRENT_TIMESTAMP + INTERVAL '30 days','assigned',false,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '19 days',CURRENT_TIMESTAMP),
(6,5,1,'Unclear translation request','A listing hidden pending clarification.',800,CURRENT_TIMESTAMP + INTERVAL '30 days','open',true,CURRENT_TIMESTAMP - INTERVAL '20 days',CURRENT_TIMESTAMP - INTERVAL '19 days',CURRENT_TIMESTAMP);


INSERT INTO proposals(proposal_id,task_id,freelancer_id,proposed_amount,message,estimated_days,status,created_at,updated_at)
OVERRIDING SYSTEM VALUE VALUES
(1,1,2,900,'I can provide a carefully reviewed translation.',3,'pending',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP),
(2,1,3,950,'I can deliver the brochure in four days.',4,'pending',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP),
(3,2,2,1800,'I can create an accessible single page.',5,'pending',CURRENT_TIMESTAMP - INTERVAL '17 days',CURRENT_TIMESTAMP),
(4,2,3,1900,'I can build the page and include mobile styling.',6,'pending',CURRENT_TIMESTAMP - INTERVAL '17 days',CURRENT_TIMESTAMP),
(5,3,1,1300,'I can summarize and visualize the survey.',4,'pending',CURRENT_TIMESTAMP - INTERVAL '16 days',CURRENT_TIMESTAMP),
(6,4,2,1100,'I can translate the menu and review terminology.',3,'accepted',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP - INTERVAL '15 days'),
(7,4,3,1150,'I can translate the menu in four days.',4,'rejected',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP - INTERVAL '15 days'),
(8,5,2,2300,'I can build the introductory website.',7,'accepted',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP - INTERVAL '15 days'),
(9,5,3,2400,'I can provide a clean website layout.',8,'rejected',CURRENT_TIMESTAMP - INTERVAL '18 days',CURRENT_TIMESTAMP - INTERVAL '15 days');

INSERT INTO assignments(assignment_id,task_id,proposal_id,agreed_amount,agreed_duration_days,status,payment_status,accepted_at,started_at,completed_at)
OVERRIDING SYSTEM VALUE VALUES
(1,4,6,1100,3,'completed','paid',CURRENT_TIMESTAMP - INTERVAL '15 days',CURRENT_TIMESTAMP - INTERVAL '14 days',CURRENT_TIMESTAMP - INTERVAL '12 days'),
(2,5,8,2300,7,'accepted','pending',CURRENT_TIMESTAMP - INTERVAL '15 days',NULL,NULL);

INSERT INTO assignment_events(event_id,assignment_id,event_type,note,delivery_url,related_delivery_id,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,1,'accepted',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '15 days'),
(2,1,'payment_created',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '15 days'),
(3,1,'started',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '14 days'),
(4,1,'delivery','First menu translation.','https://example.com/menu-v1',NULL,CURRENT_TIMESTAMP - INTERVAL '13 days'),
(5,1,'revision','Please clarify the allergy notes.',NULL,4,CURRENT_TIMESTAMP - INTERVAL '13 days' + INTERVAL '2 hours'),
(6,1,'delivery','Allergy notes revised.','https://example.com/menu-v2',NULL,CURRENT_TIMESTAMP - INTERVAL '12 days' - INTERVAL '2 hours'),
(7,1,'completed',NULL,NULL,6,CURRENT_TIMESTAMP - INTERVAL '12 days'),
(8,1,'payment_paid',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '11 days'),
(9,2,'accepted',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '15 days'),
(10,2,'payment_created',NULL,NULL,NULL,CURRENT_TIMESTAMP - INTERVAL '15 days');

INSERT INTO profile_entries(entry_id,user_id,entry_type,label,url)
OVERRIDING SYSTEM VALUE VALUES
(1,2,'skill','Translation',NULL),
(2,2,'portfolio','Selected translations','https://example.com/portfolio'),
(3,4,'skill','English communication',NULL),
(4,1,'skill','Data analysis',NULL);

INSERT INTO reviews(review_id,assignment_id,reviewer_id,reviewee_id,rating,review_text,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,1,1,2,5,'Clear delivery and prompt revisions.',CURRENT_TIMESTAMP - INTERVAL '10 days'),
(2,1,2,1,4,'Clear brief and helpful feedback.',CURRENT_TIMESTAMP - INTERVAL '10 days');


INSERT INTO reports(report_id,reporter_id,target_user_id,target_task_id,reason,status,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,4,NULL,6,'The scope of this listing is unclear.','resolved',CURRENT_TIMESTAMP - INTERVAL '3 days'),
(2,2,NULL,1,'Please clarify the brochure length.','open',CURRENT_TIMESTAMP - INTERVAL '2 days'),
(3,4,NULL,1,'Please clarify the required translation format.','open',CURRENT_TIMESTAMP - INTERVAL '1 day'),
(4,3,5,NULL,'Please check whether this is a duplicate account.','resolved',CURRENT_TIMESTAMP - INTERVAL '3 days');

INSERT INTO moderation_actions(action_id,report_id,admin_id,action_type,reason,created_at)
OVERRIDING SYSTEM VALUE VALUES
(1,1,6,'hide','Hide the listing until its scope is clarified.',CURRENT_TIMESTAMP - INTERVAL '2 days'),
(2,4,6,'dismiss','No duplicate account was found.',CURRENT_TIMESTAMP - INTERVAL '2 days');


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
