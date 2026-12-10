BEGIN;

CREATE TABLE users (
 user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 email VARCHAR(254) NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email <> ''),
 password_hash TEXT NOT NULL CHECK (btrim(password_hash) <> ''),
 display_name VARCHAR(80) NOT NULL CHECK (btrim(display_name) <> ''),
 biography TEXT NOT NULL DEFAULT '', is_admin BOOLEAN NOT NULL DEFAULT FALSE,
 account_status VARCHAR(10) NOT NULL DEFAULT 'active' CHECK(account_status IN ('active','suspended')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE categories (
 category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 name VARCHAR(80) NOT NULL CHECK(name=btrim(name) AND name<>''),
 is_active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX categories_name_uq ON categories(lower(name));
CREATE TABLE tasks (
 task_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 owner_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 category_id BIGINT NOT NULL REFERENCES categories ON DELETE RESTRICT ON UPDATE RESTRICT,
 title VARCHAR(160) NOT NULL CHECK(btrim(title)<>''), description TEXT NOT NULL CHECK(btrim(description)<>''),
 budget NUMERIC(12,2) NOT NULL CHECK(budget>0 AND budget <> 'NaN'::numeric),
 deadline TIMESTAMPTZ NOT NULL,
 status VARCHAR(8) NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','open','closed','assigned')),
 is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), published_at TIMESTAMPTZ,
 updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
 CHECK(deadline>created_at), CHECK(updated_at>=created_at),
 CHECK((status='draft' AND published_at IS NULL) OR
       (status IN ('open','assigned') AND published_at IS NOT NULL) OR status='closed'),
 CHECK(published_at IS NULL OR published_at>=created_at)
);

CREATE TABLE proposals (
 proposal_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 task_id BIGINT NOT NULL REFERENCES tasks ON DELETE RESTRICT ON UPDATE RESTRICT,
 freelancer_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 proposed_amount NUMERIC(12,2) NOT NULL CHECK(proposed_amount>0 AND proposed_amount <> 'NaN'::numeric),
 message TEXT NOT NULL CHECK(btrim(message)<>''), estimated_days INTEGER NOT NULL CHECK(estimated_days>0),
 status VARCHAR(9) NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','rejected','withdrawn')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(task_id,freelancer_id), UNIQUE(proposal_id,task_id), CHECK(updated_at>=created_at)
);
CREATE UNIQUE INDEX one_accepted_offer ON proposals(task_id) WHERE status='accepted';


CREATE TABLE assignments (
    assignment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id BIGINT NOT NULL UNIQUE REFERENCES tasks ON DELETE RESTRICT ON UPDATE RESTRICT,
    proposal_id BIGINT NOT NULL UNIQUE,
    agreed_amount NUMERIC(12,2) NOT NULL CHECK(agreed_amount>0 AND agreed_amount <> 'NaN'::numeric),
    agreed_duration_days INTEGER NOT NULL CHECK(agreed_duration_days>0),
    status VARCHAR(12) NOT NULL DEFAULT 'accepted' CHECK(status IN ('accepted','in_progress','submitted','completed','cancelled')),
    payment_status VARCHAR(9) NOT NULL DEFAULT 'pending' CHECK(payment_status IN ('pending','held','paid','cancelled','refunded')),
    accepted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ,
    FOREIGN KEY(proposal_id,task_id) REFERENCES proposals(proposal_id,task_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK((status='accepted' AND payment_status IN ('pending','held')) OR
       (status IN ('in_progress','submitted') AND payment_status='held') OR
       (status='completed' AND payment_status='paid') OR
       (status='cancelled' AND payment_status IN ('cancelled','refunded'))),
    CHECK((status IN ('accepted','cancelled') AND started_at IS NULL AND completed_at IS NULL) OR
       (status IN ('in_progress','submitted') AND started_at IS NOT NULL AND completed_at IS NULL) OR
       (status='completed' AND started_at IS NOT NULL AND completed_at IS NOT NULL)),
    CHECK((status='cancelled')=(cancelled_at IS NOT NULL)),
    CHECK(started_at IS NULL OR started_at>=accepted_at),
    CHECK(completed_at IS NULL OR completed_at>=started_at),
    CHECK(cancelled_at IS NULL OR cancelled_at>=accepted_at)
);

CREATE TABLE assignment_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    assignment_id BIGINT NOT NULL REFERENCES assignments ON DELETE RESTRICT ON UPDATE RESTRICT,
    event_type VARCHAR(20) NOT NULL CHECK(event_type IN ('accepted','started','delivery','revision','completed','cancelled','payment_created','payment_held','payment_paid','payment_cancelled','payment_refunded')),
    actor_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
    old_state VARCHAR(12), new_state VARCHAR(12) NOT NULL,
    CHECK((event_type='accepted' AND old_state IS NULL AND new_state='accepted') OR
       (event_type='payment_created' AND old_state IS NULL AND new_state='pending') OR
       (old_state IS NOT NULL AND (event_type,old_state,new_state) IN (
        ('started','accepted','in_progress'), ('delivery','in_progress','submitted'),
        ('revision','submitted','in_progress'), ('completed','submitted','completed'),
        ('cancelled','accepted','cancelled'), ('payment_held','pending','held'),
        ('payment_paid','held','paid'), ('payment_cancelled','pending','cancelled'),
        ('payment_refunded','held','refunded')))),
    note TEXT CHECK(note IS NULL OR btrim(note)<>''),
    delivery_url VARCHAR(2048) CHECK(delivery_url IS NULL OR delivery_url ~* '^https?://[^[:space:]]+$'),
    related_delivery_id BIGINT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE(event_id,assignment_id),
    FOREIGN KEY(related_delivery_id,assignment_id) REFERENCES assignment_events(event_id,assignment_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CHECK((event_type IN ('revision','completed'))=(related_delivery_id IS NOT NULL)),
    CHECK(related_delivery_id IS NULL OR related_delivery_id<event_id),
    CHECK(event_type<>'revision' OR note IS NOT NULL),
    CHECK(event_type<>'delivery' OR note IS NOT NULL OR delivery_url IS NOT NULL),
    CHECK(event_type='delivery' OR delivery_url IS NULL)
);
CREATE UNIQUE INDEX one_terminal_or_initial_event ON assignment_events(assignment_id,event_type)
 WHERE event_type NOT IN ('delivery','revision');

CREATE TABLE profile_entries (
 entry_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 user_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 entry_type VARCHAR(9) NOT NULL CHECK(entry_type IN ('skill','portfolio')),
 label VARCHAR(120) NOT NULL CHECK(label=btrim(label) AND label<>''),
 url VARCHAR(2048), created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
 CHECK((entry_type='skill' AND url IS NULL) OR
       (entry_type='portfolio' AND url IS NOT NULL AND url ~* '^https?://[^[:space:]]+$'))
);
CREATE UNIQUE INDEX profile_entry_label_uq ON profile_entries(user_id,entry_type,lower(label));
CREATE TABLE reviews (
 review_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 assignment_id BIGINT NOT NULL REFERENCES assignments ON DELETE RESTRICT ON UPDATE RESTRICT,
 reviewer_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 reviewee_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 rating SMALLINT NOT NULL CHECK(rating BETWEEN 1 AND 5), review_text TEXT NOT NULL CHECK(btrim(review_text)<>''),
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(assignment_id,reviewer_id), CHECK(reviewer_id<>reviewee_id)
);


CREATE TABLE reports (
 report_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 reporter_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 target_user_id BIGINT REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
 target_task_id BIGINT REFERENCES tasks ON DELETE RESTRICT ON UPDATE RESTRICT,
 reason TEXT NOT NULL CHECK(btrim(reason)<>''),
 status VARCHAR(8) NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
 CHECK((target_user_id IS NOT NULL)<>(target_task_id IS NOT NULL))
);

CREATE TABLE moderation_actions (
    action_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    report_id BIGINT NOT NULL REFERENCES reports ON DELETE RESTRICT ON UPDATE RESTRICT,
    admin_id BIGINT NOT NULL REFERENCES users ON DELETE RESTRICT ON UPDATE RESTRICT,
    action_type VARCHAR(10) NOT NULL CHECK(action_type IN ('dismiss','hide','restore','suspend','reactivate')),
    old_state VARCHAR(12), new_state VARCHAR(12),
    CHECK((action_type='dismiss' AND old_state IS NULL AND new_state IS NULL) OR
       (old_state IS NOT NULL AND new_state IS NOT NULL AND (action_type,old_state,new_state) IN (
        ('hide','visible','hidden'),('restore','hidden','visible'),
        ('suspend','active','suspended'),('reactivate','suspended','active')))),
    reason TEXT NOT NULL CHECK(btrim(reason)<>''), created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);



CREATE INDEX tasks_owner_idx ON tasks(owner_id);
CREATE INDEX task_search_date_idx ON tasks(status,is_hidden,category_id,published_at,task_id);
CREATE INDEX task_search_budget_idx ON tasks(status,is_hidden,budget,task_id);
CREATE INDEX proposal_freelancer_idx ON proposals(freelancer_id,status);
CREATE INDEX event_actor_idx ON assignment_events(actor_id);
CREATE INDEX event_timeline_idx ON assignment_events(assignment_id,event_id);
CREATE INDEX reviews_recipient_idx ON reviews(reviewee_id);
CREATE INDEX reports_reporter_idx ON reports(reporter_id);
CREATE INDEX reports_queue_idx ON reports(status,created_at);
CREATE INDEX reports_user_target_idx ON reports(target_user_id);
CREATE INDEX reports_task_target_idx ON reports(target_task_id);
CREATE INDEX action_report_idx ON moderation_actions(report_id,action_id);
COMMIT;
