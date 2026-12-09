BEGIN;

CREATE VIEW assignment_history AS SELECT * FROM assignment_events;

CREATE VIEW moderation_history AS
    SELECT m.*, r.target_user_id,r.target_task_id
    FROM moderation_actions m JOIN reports r USING(report_id);

CREATE FUNCTION forbid_history_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'History is immutable' USING ERRCODE='23514'; END $$;
CREATE TRIGGER event_immutable BEFORE UPDATE OR DELETE ON assignment_events FOR EACH ROW EXECUTE FUNCTION forbid_history_change();
CREATE TRIGGER moderation_immutable BEFORE UPDATE OR DELETE ON moderation_actions FOR EACH ROW EXECUTE FUNCTION forbid_history_change();
CREATE TRIGGER review_immutable BEFORE UPDATE OR DELETE ON reviews FOR EACH ROW EXECUTE FUNCTION forbid_history_change();

CREATE FUNCTION preserve_references() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME='tasks' THEN
        IF NEW.owner_id<>OLD.owner_id OR NEW.task_id<>OLD.task_id OR NEW.created_at<>OLD.created_at THEN
            RAISE EXCEPTION 'Task identity is immutable' USING ERRCODE='23514'; END IF;
        IF OLD.published_at IS NOT NULL AND NEW.published_at IS DISTINCT FROM OLD.published_at THEN
            RAISE EXCEPTION 'Publication timestamp is immutable' USING ERRCODE='23514'; END IF;
        IF EXISTS(SELECT 1 FROM assignments WHERE task_id=OLD.task_id) AND
            ROW(NEW.category_id,NEW.title,NEW.description,NEW.budget,NEW.deadline) IS DISTINCT FROM
            ROW(OLD.category_id,OLD.title,OLD.description,OLD.budget,OLD.deadline) THEN
            RAISE EXCEPTION 'Accepted task terms are immutable' USING ERRCODE='23514'; END IF;
    ELSIF TG_TABLE_NAME='proposals' THEN
        IF ROW(NEW.proposal_id,NEW.task_id,NEW.freelancer_id,NEW.created_at) IS DISTINCT FROM
     ROW(OLD.proposal_id,OLD.task_id,OLD.freelancer_id,OLD.created_at) OR
     (OLD.status<>'pending' AND NEW IS DISTINCT FROM OLD) THEN
            RAISE EXCEPTION 'Proposal identity or decided offer is immutable' USING ERRCODE='23514'; END IF;
    ELSIF TG_TABLE_NAME='assignments' THEN
        IF ROW(NEW.assignment_id,NEW.task_id,NEW.proposal_id,NEW.agreed_amount,NEW.agreed_duration_days,NEW.accepted_at)
     IS DISTINCT FROM ROW(OLD.assignment_id,OLD.task_id,OLD.proposal_id,OLD.agreed_amount,OLD.agreed_duration_days,OLD.accepted_at) THEN
            RAISE EXCEPTION 'Agreement identity and terms are immutable' USING ERRCODE='23514'; END IF;
        IF NEW.status<>OLD.status AND (OLD.status,NEW.status) NOT IN (
      ('accepted','in_progress'),('accepted','cancelled'),('in_progress','submitted'),
      ('submitted','in_progress'),('submitted','completed')) THEN
            RAISE EXCEPTION 'Invalid work transition' USING ERRCODE='23514'; END IF;
        IF NEW.payment_status<>OLD.payment_status AND (OLD.payment_status,NEW.payment_status) NOT IN (
      ('pending','held'),('pending','cancelled'),('held','paid'),('held','refunded')) THEN
            RAISE EXCEPTION 'Invalid payment transition' USING ERRCODE='23514'; END IF;
        IF (OLD.started_at IS NOT NULL AND NEW.started_at IS DISTINCT FROM OLD.started_at) OR
     (OLD.completed_at IS NOT NULL AND NEW.completed_at IS DISTINCT FROM OLD.completed_at) OR
     (OLD.cancelled_at IS NOT NULL AND NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at) THEN
            RAISE EXCEPTION 'Recorded work timestamps are immutable' USING ERRCODE='23514'; END IF;
    ELSIF TG_TABLE_NAME='reports' THEN
        IF ROW(NEW.report_id,NEW.reporter_id,NEW.target_user_id,NEW.target_task_id,NEW.reason,NEW.created_at)
     IS DISTINCT FROM ROW(OLD.report_id,OLD.reporter_id,OLD.target_user_id,OLD.target_task_id,OLD.reason,OLD.created_at) THEN
            RAISE EXCEPTION 'Complaint identity and content are immutable' USING ERRCODE='23514'; END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER task_preserve BEFORE UPDATE ON tasks FOR EACH ROW EXECUTE FUNCTION preserve_references();
CREATE TRIGGER proposal_preserve BEFORE UPDATE ON proposals FOR EACH ROW EXECUTE FUNCTION preserve_references();
CREATE TRIGGER assignment_preserve BEFORE UPDATE ON assignments FOR EACH ROW EXECUTE FUNCTION preserve_references();
CREATE TRIGGER report_preserve BEFORE UPDATE ON reports FOR EACH ROW EXECUTE FUNCTION preserve_references();

CREATE FUNCTION validate_assignment_event() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE client_id bigint; worker_id bigint; previous_state text; previous_time timestamptz;
        latest_delivery bigint; acceptance_time timestamptz;
BEGIN
    SELECT t.owner_id,p.freelancer_id,a.accepted_at INTO client_id,worker_id,acceptance_time
    FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
    WHERE a.assignment_id=NEW.assignment_id FOR UPDATE OF a;
    IF NOT FOUND THEN RETURN NEW; END IF; -- FK produces the missing-parent error.
    IF NEW.actor_id<>(CASE WHEN NEW.event_type IN ('started','delivery') THEN worker_id ELSE client_id END) THEN
        RAISE EXCEPTION 'Event actor is not the required participant' USING ERRCODE='23514'; END IF;
    SELECT new_state INTO previous_state FROM assignment_events
    WHERE assignment_id=NEW.assignment_id AND (event_type LIKE 'payment_%')=(NEW.event_type LIKE 'payment_%')
    ORDER BY event_id DESC LIMIT 1;
    IF NEW.old_state IS DISTINCT FROM previous_state THEN
        RAISE EXCEPTION 'History transition does not continue the stream' USING ERRCODE='23514'; END IF;
    SELECT created_at INTO previous_time FROM assignment_events
    WHERE assignment_id=NEW.assignment_id ORDER BY event_id DESC LIMIT 1;
    IF NEW.created_at<acceptance_time OR NEW.created_at<previous_time THEN
        RAISE EXCEPTION 'Event time goes backwards' USING ERRCODE='23514'; END IF;
    IF NEW.event_type IN ('revision','completed') THEN
        SELECT event_id INTO latest_delivery FROM assignment_events
        WHERE assignment_id=NEW.assignment_id AND event_type='delivery' ORDER BY event_id DESC LIMIT 1;
        IF latest_delivery IS NULL OR NEW.related_delivery_id IS DISTINCT FROM latest_delivery THEN
            RAISE EXCEPTION 'Decision must reference latest delivery' USING ERRCODE='23514'; END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER event_validate BEFORE INSERT ON assignment_events FOR EACH ROW EXECUTE FUNCTION validate_assignment_event();

CREATE FUNCTION validate_review() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE client_id bigint; worker_id bigint; work_status text; completion_time timestamptz;
BEGIN
    SELECT t.owner_id,p.freelancer_id,a.status,a.completed_at INTO client_id,worker_id,work_status,completion_time
    FROM assignments a JOIN tasks t USING(task_id) JOIN proposals p ON p.proposal_id=a.proposal_id
    WHERE a.assignment_id=NEW.assignment_id FOR SHARE OF a;
    IF NOT FOUND THEN RETURN NEW; END IF;
    IF work_status<>'completed' OR NEW.created_at<completion_time OR NOT (
            (NEW.reviewer_id=client_id AND NEW.reviewee_id=worker_id) OR
            (NEW.reviewer_id=worker_id AND NEW.reviewee_id=client_id)) THEN
        RAISE EXCEPTION 'Only completed-agreement participants can review each other' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER review_validate BEFORE INSERT ON reviews FOR EACH ROW EXECUTE FUNCTION validate_review();
COMMIT;
