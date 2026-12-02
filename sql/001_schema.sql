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

CREATE TABLE assignments (
 assignment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 task_id BIGINT NOT NULL UNIQUE REFERENCES tasks ON DELETE RESTRICT ON UPDATE RESTRICT,
 proposal_id BIGINT NOT NULL UNIQUE,
 agreed_amount NUMERIC(12,2) NOT NULL CHECK(agreed_amount>0 AND agreed_amount <> 'NaN'::numeric),
 agreed_duration_days INTEGER NOT NULL CHECK(agreed_duration_days>0),
 status VARCHAR(12) NOT NULL DEFAULT 'accepted' CHECK(status IN ('accepted','in_progress','submitted','completed','cancelled')),
 payment_status VARCHAR(9) NOT NULL DEFAULT 'pending' CHECK(payment_status IN ('pending','paid','cancelled')),
 accepted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ, cancelled_at TIMESTAMPTZ,
 FOREIGN KEY(proposal_id,task_id) REFERENCES proposals(proposal_id,task_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 CHECK(payment_status<>'paid' OR status='completed'),
 CHECK((payment_status='cancelled')=(status='cancelled')),
 CHECK((status IN ('accepted','cancelled') AND started_at IS NULL AND completed_at IS NULL) OR
       (status IN ('in_progress','submitted') AND started_at IS NOT NULL AND completed_at IS NULL) OR
       (status='completed' AND started_at IS NOT NULL AND completed_at IS NOT NULL)),
 CHECK((status='cancelled')=(cancelled_at IS NOT NULL)),
 CHECK(started_at IS NULL OR started_at>=accepted_at),
 CHECK(completed_at IS NULL OR completed_at>=started_at),
 CHECK(cancelled_at IS NULL OR cancelled_at>=accepted_at)
);

COMMIT;
