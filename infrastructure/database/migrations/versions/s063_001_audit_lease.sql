-- Isolated incremental correction. No data, sequence, policy, signature or permanent ACL changes.
-- Offline authority temporarily grants membership; cleanup is mandatory even after failure.
GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_delivery;
SET LOCAL ROLE eaag_s06_audit_delivery;

CREATE OR REPLACE FUNCTION audit.transition(p_org text,p_id text,p_claim text,p_operation text,
                                p_reason text DEFAULT NULL,p_ttl integer DEFAULT 30) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE locked audit.outbox%ROWTYPE; stamp timestamptz;
BEGIN
    PERFORM audit.require_scope(p_org);
    IF p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR (p_claim IS NOT NULL AND p_claim !~ '^[a-z][a-z0-9._-]{0,127}$')
       OR p_operation IS NULL OR p_operation NOT IN ('claim','ack','retry','quarantine') THEN
        RAISE EXCEPTION 'invalid audit transition' USING ERRCODE='23514';
    END IF;
    IF p_operation='claim' AND
       (p_claim IS NULL OR p_ttl IS NULL OR p_ttl NOT BETWEEN 1 AND 300) THEN
        RAISE EXCEPTION 'invalid claim bounds' USING ERRCODE='23514';
    END IF;
    IF p_operation IN ('ack','retry') AND p_claim IS NULL THEN
        RAISE EXCEPTION 'claim identity required' USING ERRCODE='23514';
    END IF;
    IF p_operation='quarantine' AND (p_reason IS NULL OR p_reason NOT IN
       ('integrity-verification-failed','retry-limit-exceeded','transport-permanent-failure')) THEN
        RAISE EXCEPTION 'invalid quarantine reason' USING ERRCODE='23514';
    END IF;

    -- RLS still applies as the existing restricted delivery owner. No unscoped ID lookup.
    -- READ COMMITTED locking returns the current version after any concurrent updater commits.
    SELECT o.* INTO locked FROM audit.outbox o
        WHERE o.audit_event_id=p_id AND EXISTS(
            SELECT 1 FROM audit.events e WHERE e.audit_event_id=o.audit_event_id
                AND e.organization_id=p_org)
        FOR UPDATE OF o;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    -- Decision boundary, NOT physical commit time. Never initialized before the locking SELECT.
    stamp := clock_timestamp();
    IF p_operation='claim' THEN
        IF locked.delivery_state<>'pending' OR locked.attempts>=5 THEN
            RETURN false;
        END IF;
        UPDATE audit.outbox SET delivery_state='claimed',attempts=locked.attempts+1,
            claim_id=p_claim,claimed_at=stamp,claim_expires_at=stamp+make_interval(secs=>p_ttl),
            last_error_reason=NULL WHERE audit_event_id=p_id;
        -- Duplicate nonce aborts the entire transition, including the preceding UPDATE.
        INSERT INTO audit.claim_ids(audit_event_id,claim_id) VALUES(p_id,p_claim);
    ELSIF p_operation IN ('ack','retry') THEN
        IF locked.delivery_state<>'claimed' OR locked.claim_id IS DISTINCT FROM p_claim
           OR locked.claim_expires_at IS NULL OR locked.claim_expires_at<=stamp THEN
            RETURN false;
        END IF;
        UPDATE audit.outbox SET
            delivery_state=CASE WHEN p_operation='ack' THEN 'acked' ELSE 'pending' END,
            claim_id=NULL,claimed_at=NULL,claim_expires_at=NULL WHERE audit_event_id=p_id;
    ELSE
        IF NOT ((locked.delivery_state='pending' AND p_claim IS NULL) OR
            (locked.delivery_state='claimed' AND p_claim IS NOT NULL
             AND locked.claim_id=p_claim AND locked.claim_expires_at>stamp)) THEN
            RETURN false;
        END IF;
        UPDATE audit.outbox SET delivery_state='quarantined',claim_id=NULL,
            claimed_at=NULL,claim_expires_at=NULL,last_error_reason=p_reason
            WHERE audit_event_id=p_id;
    END IF;
    RETURN true;
END $$;

-- CREATE OR REPLACE retains ownership and ACL. Do not DROP/recreate or reset runtime grants.
RESET ROLE;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_delivery;
