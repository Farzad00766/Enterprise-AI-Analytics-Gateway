-- Candidate only. Existing events, outbox, claim history and sequence are not rewritten.
-- All ordinary append/delivery mutations and integrity assessments use the same local
-- organization advisory transaction lock (6061). No transaction crosses transport.
CREATE TABLE audit.integrity_blocks (
    organization_id varchar(128) PRIMARY KEY,
    audit_event_id varchar(128) NOT NULL REFERENCES audit.events(audit_event_id) ON DELETE RESTRICT,
    event_sequence bigint NOT NULL CHECK (event_sequence > 0),
    reason_code varchar(64) NOT NULL CHECK (reason_code IN (
        'record-integrity-failed','chain-link-invalid','unsupported-history-representation',
        'missing-or-invalid-outbox','historical-integrity-quarantine')),
    blocked_at timestamptz NOT NULL,
    CHECK (organization_id ~ '^[a-z][a-z0-9._-]{0,127}$')
);
-- Preserve previously observed integrity quarantines across upgrade. The timestamp
-- is the migration's observation time, not the original historical failure time.
INSERT INTO audit.integrity_blocks(organization_id,audit_event_id,event_sequence,reason_code,blocked_at)
SELECT DISTINCT ON (e.organization_id) e.organization_id,e.audit_event_id,e.sequence,
    'historical-integrity-quarantine',clock_timestamp()
FROM audit.events e JOIN audit.outbox o USING(audit_event_id)
WHERE o.delivery_state='quarantined' AND o.last_error_reason='integrity-verification-failed'
ORDER BY e.organization_id,e.sequence;
ALTER TABLE audit.integrity_blocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit.integrity_blocks FORCE ROW LEVEL SECURITY;
CREATE POLICY integrity_block_read ON audit.integrity_blocks FOR SELECT TO eaag_s06_audit_delivery
    USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY integrity_block_insert ON audit.integrity_blocks FOR INSERT TO eaag_s06_audit_delivery
    WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),'')
        AND EXISTS (SELECT 1 FROM audit.events e
            WHERE e.audit_event_id=integrity_blocks.audit_event_id
              AND e.organization_id=integrity_blocks.organization_id
              AND e.sequence=integrity_blocks.event_sequence));
GRANT SELECT,INSERT ON audit.integrity_blocks TO eaag_s06_audit_delivery;
-- Existing offline migrator may inspect the retained evidence. No runtime owner or bypass.
-- FORCE RLS also applies to the non-superuser table owner, so permit its read-only inventory.
CREATE POLICY integrity_block_migrator_read ON audit.integrity_blocks FOR SELECT TO eaag_s02_migrator
    USING (true);
GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_delivery;
SET LOCAL ROLE eaag_s06_audit_delivery;

CREATE FUNCTION audit.integrity_lock(p_org text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result text;
BEGIN
    PERFORM audit.require_scope(p_org);
    IF current_setting('transaction_isolation')<>'read committed' THEN
        RAISE EXCEPTION 'unsupported audit transaction profile' USING ERRCODE='42501';
    END IF;
    PERFORM set_config('lock_timeout','5s',true);
    PERFORM pg_advisory_xact_lock(hashtextextended(p_org,6061));
    SELECT b.reason_code INTO result FROM audit.integrity_blocks b WHERE b.organization_id=p_org;
    RETURN result;
END $$;
REVOKE ALL ON FUNCTION audit.integrity_lock(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.integrity_lock(text) TO eaag_s06_dispatch;

CREATE FUNCTION audit.integrity_history(p_org text,p_after bigint,p_limit integer)
RETURNS TABLE(event_payload jsonb,delivery_state varchar,attempts integer,last_error_reason varchar)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.integrity_lock(p_org);
    IF p_after IS NULL OR p_after<0 OR p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 64 THEN
        RAISE EXCEPTION 'invalid audit history bounds' USING ERRCODE='23514';
    END IF;
    -- LEFT JOIN detects a missing outbox obligation; never silently filters missing state.
    RETURN QUERY SELECT to_jsonb(e),o.delivery_state,o.attempts,o.last_error_reason
        FROM audit.events e LEFT JOIN audit.outbox o USING(audit_event_id)
        WHERE e.organization_id=p_org AND e.sequence>p_after
        ORDER BY e.sequence LIMIT p_limit;
END $$;
REVOKE ALL ON FUNCTION audit.integrity_history(text,bigint,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.integrity_history(text,bigint,integer) TO eaag_s06_dispatch;

CREATE FUNCTION audit.integrity_block(p_org text,p_id text,p_sequence bigint,p_reason text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result text;
BEGIN
    PERFORM audit.integrity_lock(p_org);
    IF p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR p_sequence IS NULL OR p_sequence<1 OR p_reason IS NULL OR p_reason NOT IN
       ('record-integrity-failed','chain-link-invalid','unsupported-history-representation',
        'missing-or-invalid-outbox','historical-integrity-quarantine') THEN
        RAISE EXCEPTION 'invalid audit integrity block' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM audit.events e WHERE e.organization_id=p_org
        AND e.audit_event_id=p_id AND e.sequence=p_sequence) THEN
        RAISE EXCEPTION 'audit integrity identity unavailable' USING ERRCODE='42501';
    END IF;
    INSERT INTO audit.integrity_blocks(organization_id,audit_event_id,event_sequence,reason_code,blocked_at)
        VALUES(p_org,p_id,p_sequence,p_reason,clock_timestamp()) ON CONFLICT(organization_id) DO NOTHING;
    SELECT b.reason_code INTO result FROM audit.integrity_blocks b WHERE b.organization_id=p_org;
    RETURN result;
END $$;
REVOKE ALL ON FUNCTION audit.integrity_block(text,text,bigint,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.integrity_block(text,text,bigint,text) TO eaag_s06_dispatch;

CREATE FUNCTION audit.dispatch_ready(p_org text,p_id text,p_claim text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE locked audit.outbox%ROWTYPE; event_seq bigint; stamp timestamptz;
BEGIN
    IF audit.integrity_lock(p_org) IS NOT NULL THEN RETURN false; END IF;
    IF p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR p_claim IS NULL OR p_claim !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
        RAISE EXCEPTION 'invalid audit dispatch identity' USING ERRCODE='23514';
    END IF;
    SELECT e.sequence INTO event_seq FROM audit.events e WHERE e.organization_id=p_org AND e.audit_event_id=p_id;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT o.* INTO locked FROM audit.outbox o WHERE o.audit_event_id=p_id FOR UPDATE OF o;
    IF NOT FOUND THEN RETURN false; END IF;
    IF EXISTS (SELECT 1 FROM audit.events e LEFT JOIN audit.outbox o USING(audit_event_id)
        WHERE e.organization_id=p_org AND e.sequence<event_seq
        AND o.delivery_state IS DISTINCT FROM 'acked') THEN RETURN false; END IF;
    -- Post-lock database time, just before the local authorization boundary.
    stamp := clock_timestamp();
    RETURN locked.delivery_state='claimed' AND locked.claim_id IS NOT DISTINCT FROM p_claim
        AND locked.claim_expires_at IS NOT NULL AND locked.claim_expires_at>stamp;
END $$;
REVOKE ALL ON FUNCTION audit.dispatch_ready(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.dispatch_ready(text,text,text) TO eaag_s06_dispatch;

CREATE OR REPLACE FUNCTION audit.transition(p_org text,p_id text,p_claim text,p_operation text,
                                p_reason text DEFAULT NULL,p_ttl integer DEFAULT 30) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE locked audit.outbox%ROWTYPE; stamp timestamptz; block_reason text; event_seq bigint;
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

    -- Same lock as append and the bounded history assessment. Existing leases are
    -- still checked against the current row, after any wait on that row.
    block_reason := audit.integrity_lock(p_org);
    IF block_reason IS NOT NULL AND p_operation IN ('claim','ack') THEN
        RETURN false;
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
        IF EXISTS (SELECT 1 FROM audit.events e LEFT JOIN audit.outbox o USING(audit_event_id)
            WHERE e.organization_id=p_org AND e.sequence < (SELECT x.sequence FROM audit.events x
                WHERE x.organization_id=p_org AND x.audit_event_id=p_id)
            AND o.delivery_state IS DISTINCT FROM 'acked') THEN
            RETURN false;
        END IF;
        -- Refresh time after the eligibility read; no pre-lock lease timestamp.
        stamp := clock_timestamp();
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
        -- Rejected quarantine attempts must not mutate the organization latch.
        -- A separately verified history fault uses integrity_block in its own transaction.
        IF p_reason='integrity-verification-failed' THEN
            SELECT e.sequence INTO event_seq FROM audit.events e WHERE e.organization_id=p_org
                AND e.audit_event_id=p_id;
            PERFORM audit.integrity_block(p_org,p_id,event_seq,'record-integrity-failed');
        END IF;
        UPDATE audit.outbox SET delivery_state='quarantined',claim_id=NULL,
            claimed_at=NULL,claim_expires_at=NULL,last_error_reason=p_reason
            WHERE audit_event_id=p_id;
    END IF;
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION audit.recover(p_org text) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE affected integer;
BEGIN
    PERFORM audit.integrity_lock(p_org);
    UPDATE audit.outbox o SET delivery_state='pending',claim_id=NULL,claimed_at=NULL,claim_expires_at=NULL
        WHERE o.delivery_state='claimed' AND o.claim_expires_at<=clock_timestamp();
    GET DIAGNOSTICS affected=ROW_COUNT;
    RETURN affected;
END $$;

RESET ROLE;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_delivery;
