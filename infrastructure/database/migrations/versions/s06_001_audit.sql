-- Audit Management owned durable intent + outbox. Append-only events, mutable delivery state.
-- Roles must be provisioned NOLOGIN/NOINHERIT/NOBYPASSRLS, non-owner, with no runtime members.
-- This is a candidate migration; not applied. Tenant scope is bound to eaag.organization_id.

CREATE SCHEMA audit;
-- Temporary transfer prerequisite, revoked before migration completes.
GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_writer,eaag_s06_audit_reader,eaag_s06_audit_delivery;

CREATE SEQUENCE audit.audit_sequence;

CREATE TABLE audit.events (
    sequence bigint PRIMARY KEY DEFAULT nextval('audit.audit_sequence'),
    audit_event_id varchar(128) NOT NULL UNIQUE,
    schema_version varchar(16) NOT NULL,
    event_type varchar(64) NOT NULL,
    occurred_at timestamptz NOT NULL,
    principal_id varchar(128),
    principal_type varchar(32),
    scope_type varchar(16) NOT NULL,
    organization_id varchar(128),
    workspace_id varchar(128),
    action varchar(128) NOT NULL,
    resource_id varchar(128),
    resource_kind varchar(512),
    resource_revision varchar(128),
    outcome varchar(16) NOT NULL,
    reason_code varchar(128) NOT NULL,
    request_id varchar(128) NOT NULL,
    correlation_id varchar(128) NOT NULL,
    execution_id varchar(128),
    policy_decision_id varchar(128),
    classification varchar(128) NOT NULL,
    changed_field_names jsonb NOT NULL,
    attempt_id varchar(128),
    destination_id varchar(128),
    actor_resolution varchar(16) NOT NULL,
    previous_digest char(64),
    integrity_digest char(64) NOT NULL,
    CONSTRAINT audit_scope_check CHECK (
        (scope_type='organization' AND organization_id IS NOT NULL AND workspace_id IS NULL)
        OR (scope_type='workspace' AND organization_id IS NOT NULL AND workspace_id IS NOT NULL)),
    CONSTRAINT audit_organization_identifier CHECK (
        organization_id ~ '^[a-z][a-z0-9._-]{0,127}$'),
    CONSTRAINT audit_workspace_identifier CHECK (
        workspace_id IS NULL OR workspace_id ~ '^[a-z][a-z0-9._-]{0,127}$'),
    CONSTRAINT audit_resolution_check CHECK (actor_resolution IN ('authenticated','unresolved')),
    CONSTRAINT audit_outcome_check CHECK (outcome IN ('succeeded','denied','failed','cancelled')),
    CONSTRAINT audit_workspace_owner_check CHECK (workspace_id IS NULL OR organization_id IS NOT NULL),
    CONSTRAINT audit_digest_check CHECK (
        integrity_digest ~ '^[0-9a-f]{64}$'
        AND (previous_digest IS NULL OR previous_digest ~ '^[0-9a-f]{64}$'))
);

CREATE TABLE audit.outbox (
    audit_event_id varchar(128) PRIMARY KEY
        REFERENCES audit.events(audit_event_id) ON DELETE RESTRICT,
    delivery_state varchar(16) NOT NULL DEFAULT 'pending',
    attempts integer NOT NULL DEFAULT 0,
    claim_id varchar(128),
    claimed_at timestamptz,
    claim_expires_at timestamptz,
    last_error_reason varchar(512),
    CONSTRAINT audit_delivery_state_check CHECK (
        delivery_state IN ('pending','claimed','acked','quarantined')),
    CONSTRAINT audit_attempts_check CHECK (attempts BETWEEN 0 AND 1000000),
    CONSTRAINT audit_claim_check CHECK (
        (delivery_state<>'claimed' AND claim_id IS NULL
         AND claimed_at IS NULL AND claim_expires_at IS NULL)
        OR (delivery_state='claimed' AND claim_id IS NOT NULL
            AND claim_id ~ '^[a-z][a-z0-9._-]{0,127}$'
            AND claimed_at IS NOT NULL AND claim_expires_at IS NOT NULL
            AND claim_expires_at>claimed_at))
);

REVOKE ALL ON SCHEMA audit FROM PUBLIC;
CREATE INDEX audit_event_partition ON audit.events(organization_id,sequence);
-- Nonces are retained; at most five accepted claims per event.
CREATE TABLE audit.claim_ids (
    audit_event_id varchar(128) NOT NULL REFERENCES audit.events(audit_event_id),
    claim_id varchar(128) NOT NULL,
    PRIMARY KEY(audit_event_id,claim_id)
);
GRANT USAGE ON SCHEMA audit TO eaag_s06_audit_writer,eaag_s06_audit_reader,
    eaag_s06_audit_delivery,eaag_s06_audit,eaag_s06_read,eaag_s06_dispatch;
GRANT USAGE,SELECT ON SEQUENCE audit.audit_sequence TO eaag_s06_audit_writer;
-- Function owner is not a table owner and remains subject to RLS. SELECT is required for
-- RETURNING, duplicate-content comparison, chain-head selection and capacity inspection.
GRANT INSERT,SELECT ON audit.events TO eaag_s06_audit_writer;
GRANT INSERT,SELECT ON audit.outbox TO eaag_s06_audit_writer;

-- Immutable content: only the append capability (or migrator) inserts; no runtime UPDATE/DELETE.
CREATE FUNCTION audit.append_event(
    p_audit_event_id varchar,p_schema_version varchar,p_event_type varchar,p_occurred_at timestamptz,
    p_principal_id varchar,p_principal_type varchar,p_scope_type varchar,p_organization_id varchar,
    p_workspace_id varchar,p_action varchar,p_resource_id varchar,p_resource_kind varchar,
    p_resource_revision varchar,p_outcome varchar,p_reason_code varchar,p_request_id varchar,
    p_correlation_id varchar,p_execution_id varchar,p_policy_decision_id varchar,
    p_classification varchar,p_changed_field_names jsonb,p_attempt_id varchar,p_destination_id varchar,
    p_actor_resolution varchar,p_previous_digest char(64),p_integrity_digest char(64)
) RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE seq bigint; existing audit.events%ROWTYPE; head_digest text; field_value text;
BEGIN
    -- Closed, bounded flattened canonical payload. No arbitrary metadata object is accepted.
    FOREACH field_value IN ARRAY ARRAY[p_audit_event_id,p_action,p_reason_code,p_request_id,
        p_correlation_id,p_classification] LOOP
        IF field_value IS NULL OR field_value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
            RAISE EXCEPTION 'invalid required audit identifier' USING ERRCODE='23514';
        END IF;
    END LOOP;
    FOREACH field_value IN ARRAY ARRAY[p_principal_id,p_workspace_id,p_resource_id,
        p_resource_revision,p_execution_id,p_policy_decision_id,p_attempt_id,p_destination_id] LOOP
        IF field_value IS NOT NULL AND field_value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
            RAISE EXCEPTION 'invalid optional audit identifier' USING ERRCODE='23514';
        END IF;
    END LOOP;
    IF p_schema_version IS DISTINCT FROM 'v1alpha1' OR p_event_type IS NULL
       OR p_event_type NOT IN ('authentication','authorization-denied','membership-change',
       'role-assignment','policy-change','secret-access','resource-publish','discovery',
       'query-execution','tool-execution','pipeline-execution','ai-exposure','bi-export',
       'configuration-import','configuration-export','extension-install','organization-change',
       'workspace-change','principal-change','secret-metadata-change','audit-read','resource-read',
       'policy-preview') OR p_outcome IS NULL
       OR p_outcome NOT IN ('succeeded','denied','failed','cancelled') THEN
        RAISE EXCEPTION 'invalid audit enumeration' USING ERRCODE='23514';
    END IF;
    IF p_actor_resolution='authenticated' THEN
        IF p_principal_id IS NULL OR p_principal_type IS NULL
           OR p_principal_type NOT IN ('human-user','service-account','external-application',
                                      'mcp-client','runtime-identity') THEN
            RAISE EXCEPTION 'invalid authenticated actor' USING ERRCODE='23514';
        END IF;
    ELSIF p_actor_resolution='unresolved' THEN
        IF p_principal_id IS NOT NULL OR p_principal_type IS NOT NULL
           OR p_event_type<>'authentication' OR p_outcome NOT IN ('denied','failed') THEN
            RAISE EXCEPTION 'invalid unresolved actor' USING ERRCODE='23514';
        END IF;
    ELSE
        RAISE EXCEPTION 'invalid actor resolution' USING ERRCODE='23514';
    END IF;
    IF (p_resource_id IS NULL AND (p_resource_kind IS NOT NULL OR p_resource_revision IS NOT NULL))
       OR (p_resource_id IS NOT NULL AND (p_resource_kind IS NULL
           OR length(p_resource_kind) NOT BETWEEN 1 AND 512
           OR p_resource_kind ~ '[\x01-\x1f\x7f]')) THEN
        RAISE EXCEPTION 'invalid resource reference' USING ERRCODE='23514';
    END IF;
    IF p_occurred_at IS NULL OR NOT isfinite(p_occurred_at)
       OR p_occurred_at<'0001-01-01 UTC'::timestamptz
       OR p_occurred_at>='10000-01-01 UTC'::timestamptz
       OR p_integrity_digest IS NULL OR p_integrity_digest !~ '^[0-9a-f]{64}$'
       OR (p_previous_digest IS NOT NULL AND p_previous_digest !~ '^[0-9a-f]{64}$') THEN
        RAISE EXCEPTION 'invalid audit timestamp or digest' USING ERRCODE='23514';
    END IF;
    IF p_changed_field_names IS NULL OR jsonb_typeof(p_changed_field_names)<>'array' THEN
        RAISE EXCEPTION 'invalid audit metadata shape' USING ERRCODE='23514';
    END IF;
    IF jsonb_array_length(p_changed_field_names)>256 OR EXISTS(
        SELECT 1 FROM jsonb_array_elements(p_changed_field_names) AS item(value)
        WHERE jsonb_typeof(item.value)<>'string'
           OR (item.value#>>'{}') !~ '^[a-z][a-z0-9._-]{0,127}$')
       OR (SELECT count(*) FROM jsonb_array_elements(p_changed_field_names)) <>
          (SELECT count(DISTINCT item.value)
           FROM jsonb_array_elements(p_changed_field_names) AS item(value)) THEN
        RAISE EXCEPTION 'invalid bounded audit metadata' USING ERRCODE='23514';
    END IF;
    IF p_scope_type='platform' THEN
        RAISE EXCEPTION 'platform audit write deferred' USING ERRCODE='42501';
    END IF;
    IF p_scope_type IN ('organization','workspace') THEN
        IF nullif(current_setting('eaag.organization_id',true),'') IS NULL
           OR p_organization_id IS NULL
           OR p_organization_id !~ '^[a-z][a-z0-9._-]{0,127}$'
           OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_organization_id THEN
            RAISE EXCEPTION 'audit scope mismatch' USING ERRCODE='42501';
        END IF;
        IF p_scope_type='workspace' AND p_workspace_id IS NULL THEN
            RAISE EXCEPTION 'workspace audit requires workspace' USING ERRCODE='23514';
        END IF;
        IF p_scope_type='organization' AND p_workspace_id IS NOT NULL THEN
            RAISE EXCEPTION 'organization audit forbids workspace' USING ERRCODE='23514';
        END IF;
        -- No reviewed owning-context workspace projection is wired into this candidate yet.
        -- Reject rather than trusting an organization/workspace pair supplied by the caller.
        IF p_scope_type='workspace' THEN
            RAISE EXCEPTION 'workspace audit ownership validation unavailable' USING ERRCODE='42501';
        END IF;
    ELSE
        RAISE EXCEPTION 'unsupported audit scope' USING ERRCODE='42501';
    END IF;
    -- Same-organization append serialization is transaction-bound, not process-local.
    -- Require READ COMMITTED: each post-lock statement obtains a fresh committed snapshot.
    -- SERIALIZABLE integration remains blocked pending its separately tested coordinator path.
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'unsupported audit transaction profile' USING ERRCODE='42501';
    END IF;
    PERFORM set_config('lock_timeout','5s',true);
    PERFORM pg_advisory_xact_lock(hashtextextended(p_organization_id,6061));
    SELECT * INTO existing FROM audit.events WHERE audit_event_id=p_audit_event_id;
    IF FOUND THEN
        IF ROW(existing.schema_version,existing.event_type,existing.occurred_at,
            existing.principal_id,existing.principal_type,existing.scope_type,
            existing.organization_id,existing.workspace_id,existing.action,
            existing.resource_id,existing.resource_kind,existing.resource_revision,
            existing.outcome,existing.reason_code,existing.request_id,existing.correlation_id,
            existing.execution_id,existing.policy_decision_id,existing.classification,
            existing.changed_field_names,existing.attempt_id,existing.destination_id,
            existing.actor_resolution,existing.integrity_digest)
          IS DISTINCT FROM
           ROW(p_schema_version,p_event_type,p_occurred_at,p_principal_id,p_principal_type,
            p_scope_type,p_organization_id,p_workspace_id,p_action,p_resource_id,p_resource_kind,
            p_resource_revision,p_outcome,p_reason_code,p_request_id,p_correlation_id,
            p_execution_id,p_policy_decision_id,p_classification,p_changed_field_names,
            p_attempt_id,p_destination_id,p_actor_resolution,p_integrity_digest) THEN
            RAISE EXCEPTION 'conflicting audit identity' USING ERRCODE='23505';
        END IF;
        RETURN QUERY SELECT existing.sequence,existing.previous_digest::text;
        RETURN;
    END IF;
    -- Quarantined and claimed events remain undelivered obligations. Only ack releases
    -- backlog capacity; immutable event storage is retained and is not bounded by this count.
    IF (SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id)
        WHERE e.organization_id=p_organization_id AND o.delivery_state<>'acked') >= 1024 THEN
        RAISE EXCEPTION 'audit capacity exhausted' USING ERRCODE='53000';
    END IF;
    SELECT integrity_digest INTO head_digest FROM audit.events
        WHERE organization_id=p_organization_id ORDER BY sequence DESC LIMIT 1;
    IF p_previous_digest IS DISTINCT FROM head_digest THEN
        RAISE EXCEPTION 'stale audit chain head' USING ERRCODE='40001';
    END IF;
    INSERT INTO audit.events (
        audit_event_id,schema_version,event_type,occurred_at,principal_id,principal_type,
        scope_type,organization_id,workspace_id,action,resource_id,resource_kind,resource_revision,
        outcome,reason_code,request_id,correlation_id,execution_id,policy_decision_id,
        classification,changed_field_names,attempt_id,destination_id,actor_resolution,
        previous_digest,integrity_digest
    ) VALUES (
        p_audit_event_id,p_schema_version,p_event_type,p_occurred_at,p_principal_id,p_principal_type,
        p_scope_type,p_organization_id,p_workspace_id,p_action,p_resource_id,p_resource_kind,p_resource_revision,
        p_outcome,p_reason_code,p_request_id,p_correlation_id,p_execution_id,p_policy_decision_id,
        p_classification,p_changed_field_names,p_attempt_id,p_destination_id,p_actor_resolution,
        p_previous_digest,p_integrity_digest
    ) RETURNING sequence INTO seq;
    INSERT INTO audit.outbox (audit_event_id,delivery_state,attempts)
        VALUES (p_audit_event_id,'pending',0);
    RETURN QUERY SELECT seq,p_previous_digest::text;
END $$;
ALTER FUNCTION audit.append_event(varchar,varchar,varchar,timestamptz,varchar,varchar,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    varchar,jsonb,varchar,varchar,varchar,char,char) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.append_event(varchar,varchar,varchar,timestamptz,varchar,varchar,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    varchar,jsonb,varchar,varchar,varchar,char,char) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.append_event(varchar,varchar,varchar,timestamptz,varchar,varchar,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    varchar,jsonb,varchar,varchar,varchar,char,char) TO eaag_s06_audit;

-- Scoped read and delivery. No ordinary runtime owns audit tables or bypasses RLS.
ALTER TABLE audit.events ENABLE ROW LEVEL SECURITY;
CREATE POLICY audit_writer_read ON audit.events FOR SELECT TO eaag_s06_audit_writer
    USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY audit_writer_insert ON audit.events FOR INSERT TO eaag_s06_audit_writer
    WITH CHECK(organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY audit_reader_scope ON audit.events FOR SELECT TO eaag_s06_audit_reader
    USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY audit_delivery_read ON audit.events FOR SELECT TO eaag_s06_audit_delivery
    USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));

ALTER TABLE audit.outbox ENABLE ROW LEVEL SECURITY;
-- Scope is derived from the FK-linked immutable event; it is never duplicated in outbox.
-- Each policy role has scoped SELECT on events; the subquery also runs through event RLS.
CREATE POLICY audit_writer_outbox_read ON audit.outbox FOR SELECT TO eaag_s06_audit_writer
    USING(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
CREATE POLICY audit_writer_outbox_insert ON audit.outbox FOR INSERT TO eaag_s06_audit_writer
    WITH CHECK(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
CREATE POLICY audit_reader_outbox ON audit.outbox FOR SELECT TO eaag_s06_audit_reader
    USING(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
CREATE POLICY audit_delivery_state ON audit.outbox FOR SELECT TO eaag_s06_audit_delivery
    USING(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
CREATE POLICY audit_delivery_update ON audit.outbox FOR UPDATE TO eaag_s06_audit_delivery
    USING(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')))
    WITH CHECK(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));

GRANT SELECT ON audit.events,audit.outbox TO eaag_s06_audit_reader;
GRANT SELECT ON audit.events,audit.outbox TO eaag_s06_audit_delivery;
GRANT UPDATE(delivery_state,attempts,claim_id,claimed_at,claim_expires_at,last_error_reason)
    ON audit.outbox TO eaag_s06_audit_delivery;

-- Internal, invoker-rights scope guard. GUC is a trusted acquisition binding, NOT identity.
CREATE FUNCTION audit.require_scope(p_org text) RETURNS text
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF p_org IS NULL OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org THEN
        RAISE EXCEPTION 'audit scope unavailable' USING ERRCODE='42501';
    END IF;
    RETURN p_org;
END $$;
REVOKE ALL ON FUNCTION audit.require_scope(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.require_scope(text)
    TO eaag_s06_audit_writer,eaag_s06_audit_reader,eaag_s06_audit_delivery;

CREATE FUNCTION audit.append_head(p_org text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result text;
BEGIN
    PERFORM audit.require_scope(p_org);
    IF current_setting('transaction_isolation')<>'read committed' THEN
        RAISE EXCEPTION 'unsupported audit transaction profile' USING ERRCODE='42501';
    END IF;
    PERFORM set_config('lock_timeout','5s',true);
    PERFORM pg_advisory_xact_lock(hashtextextended(p_org,6061));
    SELECT integrity_digest INTO result FROM audit.events
        WHERE organization_id=p_org ORDER BY sequence DESC LIMIT 1;
    RETURN result;
END $$;
ALTER FUNCTION audit.append_head(text) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.append_head(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.append_head(text) TO eaag_s06_audit;

CREATE FUNCTION audit.read_event(p_org text,p_id text) RETURNS SETOF audit.events
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.require_scope(p_org);
    IF p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
        RAISE EXCEPTION 'invalid audit reference' USING ERRCODE='23514';
    END IF;
    RETURN QUERY SELECT * FROM audit.events WHERE organization_id=p_org AND audit_event_id=p_id;
END $$;
ALTER FUNCTION audit.read_event(text,text) OWNER TO eaag_s06_audit_reader;
REVOKE ALL ON FUNCTION audit.read_event(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.read_event(text,text) TO eaag_s06_read;

CREATE FUNCTION audit.counts(p_org text)
RETURNS TABLE(events bigint,undelivered bigint,pending bigint)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.require_scope(p_org);
    RETURN QUERY SELECT count(*),count(*) FILTER(WHERE o.delivery_state<>'acked'),
        count(*) FILTER(WHERE o.delivery_state='pending')
        FROM audit.events e JOIN audit.outbox o USING(audit_event_id) WHERE e.organization_id=p_org;
END $$;
ALTER FUNCTION audit.counts(text) OWNER TO eaag_s06_audit_reader;
REVOKE ALL ON FUNCTION audit.counts(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.counts(text) TO eaag_s06_read,eaag_s06_dispatch,eaag_s06_audit;

CREATE FUNCTION audit.delivery_row(p_org text,p_id text) RETURNS SETOF audit.outbox
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.require_scope(p_org);
    RETURN QUERY SELECT o.* FROM audit.outbox o JOIN audit.events e USING(audit_event_id)
        WHERE e.organization_id=p_org AND o.audit_event_id=p_id;
END $$;
ALTER FUNCTION audit.delivery_row(text,text) OWNER TO eaag_s06_audit_reader;
REVOKE ALL ON FUNCTION audit.delivery_row(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.delivery_row(text,text) TO eaag_s06_read;

CREATE FUNCTION audit.pending_events(p_org text,p_limit integer)
RETURNS TABLE(event_payload jsonb,delivery_state varchar,attempts integer,
              claimed_at timestamptz,claim_expires_at timestamptz,last_error_reason varchar)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.require_scope(p_org);
    IF p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 256 THEN
        RAISE EXCEPTION 'invalid delivery batch' USING ERRCODE='23514';
    END IF;
    RETURN QUERY SELECT to_jsonb(e),o.delivery_state,o.attempts,o.claimed_at,o.claim_expires_at,
        o.last_error_reason FROM audit.events e JOIN audit.outbox o USING(audit_event_id)
        WHERE e.organization_id=p_org AND o.delivery_state='pending'
        ORDER BY e.sequence LIMIT p_limit;
END $$;
ALTER FUNCTION audit.pending_events(text,integer) OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.pending_events(text,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.pending_events(text,integer) TO eaag_s06_dispatch;

-- Closed transition registry: no arbitrary column update or state assignment by runtime.
CREATE FUNCTION audit.transition(p_org text,p_id text,p_claim text,p_operation text,
                                p_reason text DEFAULT NULL,p_ttl integer DEFAULT 30) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE affected integer; stamp timestamptz:=clock_timestamp();
BEGIN
    PERFORM audit.require_scope(p_org);
    IF p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR (p_claim IS NOT NULL AND p_claim !~ '^[a-z][a-z0-9._-]{0,127}$')
       OR p_operation IS NULL OR p_operation NOT IN ('claim','ack','retry','quarantine') THEN
        RAISE EXCEPTION 'invalid audit transition' USING ERRCODE='23514';
    END IF;
    IF p_operation='claim' THEN
        IF p_claim IS NULL OR p_ttl IS NULL OR p_ttl NOT BETWEEN 1 AND 300 THEN
            RAISE EXCEPTION 'invalid claim bounds' USING ERRCODE='23514';
        END IF;
        UPDATE audit.outbox o SET delivery_state='claimed',attempts=o.attempts+1,
            claim_id=p_claim,claimed_at=stamp,claim_expires_at=stamp+make_interval(secs=>p_ttl),
            last_error_reason=NULL
            WHERE o.audit_event_id=p_id AND o.delivery_state='pending' AND o.attempts<5;
        GET DIAGNOSTICS affected=ROW_COUNT;
        IF affected=1 THEN
            INSERT INTO audit.claim_ids(audit_event_id,claim_id) VALUES(p_id,p_claim);
        END IF;
        RETURN affected=1;
    ELSIF p_operation IN ('ack','retry') THEN
        IF p_claim IS NULL THEN
            RAISE EXCEPTION 'claim identity required' USING ERRCODE='23514';
        END IF;
        -- Both current claim identity and database-clock expiry fence acknowledgment.
        UPDATE audit.outbox o SET delivery_state=CASE WHEN p_operation='ack' THEN 'acked' ELSE 'pending' END,
            claim_id=NULL,claimed_at=NULL,claim_expires_at=NULL
            WHERE o.audit_event_id=p_id AND o.delivery_state='claimed'
              AND o.claim_id=p_claim AND o.claim_expires_at>stamp;
    ELSE
        IF p_reason IS NULL OR p_reason NOT IN ('integrity-verification-failed',
            'retry-limit-exceeded','transport-permanent-failure') THEN
            RAISE EXCEPTION 'invalid quarantine reason' USING ERRCODE='23514';
        END IF;
        UPDATE audit.outbox o SET delivery_state='quarantined',claim_id=NULL,
            claimed_at=NULL,claim_expires_at=NULL,last_error_reason=p_reason
            WHERE o.audit_event_id=p_id AND (
                (o.delivery_state='pending' AND p_claim IS NULL)
                OR (o.delivery_state='claimed' AND o.claim_id=p_claim AND o.claim_expires_at>stamp));
    END IF;
    GET DIAGNOSTICS affected=ROW_COUNT;
    RETURN affected=1;
END $$;
ALTER FUNCTION audit.transition(text,text,text,text,text,integer) OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.transition(text,text,text,text,text,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.transition(text,text,text,text,text,integer) TO eaag_s06_dispatch;

CREATE FUNCTION audit.recover(p_org text) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE affected integer;
BEGIN
    PERFORM audit.require_scope(p_org);
    UPDATE audit.outbox o SET delivery_state='pending',claim_id=NULL,claimed_at=NULL,claim_expires_at=NULL
        WHERE o.delivery_state='claimed' AND o.claim_expires_at<=clock_timestamp();
    GET DIAGNOSTICS affected=ROW_COUNT;
    RETURN affected;
END $$;
ALTER FUNCTION audit.recover(text) OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.recover(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.recover(text) TO eaag_s06_dispatch;

-- At most five claim nonces per event; prevents reuse by restarted/stale workers.
ALTER TABLE audit.claim_ids ENABLE ROW LEVEL SECURITY;
CREATE POLICY claim_scope_read ON audit.claim_ids FOR SELECT TO eaag_s06_audit_delivery
    USING(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=claim_ids.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
CREATE POLICY claim_scope_insert ON audit.claim_ids FOR INSERT TO eaag_s06_audit_delivery
    WITH CHECK(EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=claim_ids.audit_event_id
        AND e.organization_id=nullif(current_setting('eaag.organization_id',true),'')));
GRANT SELECT,INSERT ON audit.claim_ids TO eaag_s06_audit_delivery;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_writer,eaag_s06_audit_reader,eaag_s06_audit_delivery;
