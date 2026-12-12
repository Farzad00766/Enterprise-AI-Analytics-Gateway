-- Isolated incremental candidate. No historical event, outbox, claim-history, integrity-block,
-- sequence or ownership row is rewritten. v1alpha1 rows keep their exact columns and digests.
-- The whole-row projection of audit.events changes only because four nullable columns are added.

-- Versioned dual-actor attribution columns; NULL for every historical v1alpha1 row.
ALTER TABLE audit.events ADD COLUMN initiating_principal_id varchar(128);
ALTER TABLE audit.events ADD COLUMN initiating_principal_type varchar(32);
ALTER TABLE audit.events ADD COLUMN executing_principal_id varchar(128);
ALTER TABLE audit.events ADD COLUMN executing_principal_type varchar(32);

ALTER TABLE audit.events ADD CONSTRAINT audit_actor_identifier_check CHECK (
    (initiating_principal_id IS NULL OR initiating_principal_id ~ '^[a-z][a-z0-9._-]{0,127}$')
    AND (executing_principal_id IS NULL OR executing_principal_id ~ '^[a-z][a-z0-9._-]{0,127}$')
    AND (initiating_principal_type IS NULL OR initiating_principal_type IN
        ('human-user','service-account','external-application','mcp-client','runtime-identity'))
    AND (executing_principal_type IS NULL OR executing_principal_type IN
        ('human-user','service-account','external-application','mcp-client','runtime-identity')));

-- The schema_version discriminates the representation. v1alpha1 rows never carry the new columns;
-- v1alpha2 rows always carry a distinct initiating/executing pair with an unused legacy principal.
ALTER TABLE audit.events ADD CONSTRAINT audit_actor_model_check CHECK (
    (schema_version = 'v1alpha1'
        AND initiating_principal_id IS NULL AND initiating_principal_type IS NULL
        AND executing_principal_id IS NULL AND executing_principal_type IS NULL)
    OR (schema_version = 'v1alpha2'
        AND principal_id IS NULL AND principal_type IS NULL
        AND actor_resolution = 'authenticated'
        AND initiating_principal_id IS NOT NULL AND initiating_principal_type IS NOT NULL
        AND executing_principal_id IS NOT NULL AND executing_principal_type IS NOT NULL
        AND initiating_principal_id <> executing_principal_id));

-- Organization owns the bounded Workspace existence projection. FORCE RLS remains active.
SET LOCAL ROLE eaag_s02_owner;
GRANT USAGE ON SCHEMA organization TO eaag_s06_audit_reader;
GRANT SELECT(organization_id,workspace_id) ON organization.workspaces TO eaag_s06_audit_reader;
CREATE POLICY audit_workspace_owner_read ON organization.workspaces
    FOR SELECT TO eaag_s06_audit_reader
    USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
RESET ROLE;

GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_reader,eaag_s06_audit_writer;
SET LOCAL ROLE eaag_s06_audit_reader;
CREATE FUNCTION audit.workspace_owned(p_org text,p_ws text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM audit.require_scope(p_org);
    RETURN EXISTS (SELECT 1 FROM organization.workspaces w
        WHERE w.organization_id=p_org AND w.workspace_id=p_ws);
END $$;
REVOKE ALL ON FUNCTION audit.workspace_owned(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.workspace_owned(text,text) TO eaag_s06_audit_writer;
RESET ROLE;

-- Keep block table access with its existing FORCE RLS capability owner.
SET LOCAL ROLE eaag_s06_audit_delivery;
GRANT EXECUTE ON FUNCTION audit.integrity_lock(text) TO eaag_s06_audit_writer;
RESET ROLE;
SET LOCAL ROLE eaag_s06_audit_writer;
CREATE FUNCTION audit.integrity_status(p_org text) RETURNS text
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT coalesce(audit.integrity_lock(p_org),'clear');
$$;
REVOKE ALL ON FUNCTION audit.integrity_status(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.integrity_status(text) TO eaag_s06_audit;

-- Versioned append capability. Owned by the writer; verifies Workspace ownership authoritatively
-- and persists the dual-actor representation atomically with the event and outbox obligation.
CREATE FUNCTION audit.append_event_v2(
    p_audit_event_id varchar,p_schema_version varchar,p_event_type varchar,p_occurred_at timestamptz,
    p_scope_type varchar,p_organization_id varchar,p_workspace_id varchar,
    p_action varchar,p_resource_id varchar,p_resource_kind varchar,p_resource_revision varchar,
    p_outcome varchar,p_reason_code varchar,p_request_id varchar,p_correlation_id varchar,
    p_execution_id varchar,p_policy_decision_id varchar,p_classification varchar,
    p_changed_field_names jsonb,p_attempt_id varchar,p_destination_id varchar,
    p_initiating_principal_id varchar,p_initiating_principal_type varchar,
    p_executing_principal_id varchar,p_executing_principal_type varchar,
    p_previous_digest char(64),p_integrity_digest char(64)
) RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE seq bigint; existing audit.events%ROWTYPE; head_digest text; field_value text;
BEGIN
    FOREACH field_value IN ARRAY ARRAY[p_audit_event_id,p_action,p_reason_code,p_request_id,
        p_correlation_id,p_classification,p_initiating_principal_id,p_executing_principal_id] LOOP
        IF field_value IS NULL OR field_value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
            RAISE EXCEPTION 'invalid required audit identifier' USING ERRCODE='23514';
        END IF;
    END LOOP;
    FOREACH field_value IN ARRAY ARRAY[p_workspace_id,p_resource_id,p_resource_revision,
        p_execution_id,p_policy_decision_id,p_attempt_id,p_destination_id] LOOP
        IF field_value IS NOT NULL AND field_value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
            RAISE EXCEPTION 'invalid optional audit identifier' USING ERRCODE='23514';
        END IF;
    END LOOP;
    IF p_schema_version IS DISTINCT FROM 'v1alpha2' OR p_event_type IS NULL
       OR p_event_type NOT IN ('authentication','authorization-denied','membership-change',
       'role-assignment','policy-change','secret-access','resource-publish','discovery',
       'query-execution','tool-execution','pipeline-execution','ai-exposure','bi-export',
       'configuration-import','configuration-export','extension-install','organization-change',
       'workspace-change','principal-change','secret-metadata-change','audit-read','resource-read',
       'policy-preview') OR p_outcome IS NULL
       OR p_outcome NOT IN ('succeeded','denied','failed','cancelled') THEN
        RAISE EXCEPTION 'invalid audit enumeration' USING ERRCODE='23514';
    END IF;
    IF p_initiating_principal_type IS NULL OR p_initiating_principal_type NOT IN
        ('human-user','service-account','external-application','mcp-client','runtime-identity')
       OR p_executing_principal_type IS NULL OR p_executing_principal_type NOT IN
        ('human-user','service-account','external-application','mcp-client','runtime-identity')
       OR p_initiating_principal_id IS NULL OR p_executing_principal_id IS NULL
       OR p_initiating_principal_id = p_executing_principal_id THEN
        RAISE EXCEPTION 'invalid dual actor attribution' USING ERRCODE='23514';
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
    IF nullif(current_setting('eaag.organization_id',true),'') IS NULL
       OR p_organization_id IS NULL
       OR p_organization_id !~ '^[a-z][a-z0-9._-]{0,127}$'
       OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_organization_id THEN
        RAISE EXCEPTION 'audit scope mismatch' USING ERRCODE='42501';
    END IF;
    IF p_scope_type='workspace' THEN
        IF p_workspace_id IS NULL THEN
            RAISE EXCEPTION 'workspace audit requires workspace' USING ERRCODE='23514';
        END IF;
    ELSIF p_scope_type='organization' THEN
        IF p_workspace_id IS NOT NULL THEN
            RAISE EXCEPTION 'organization audit forbids workspace' USING ERRCODE='23514';
        END IF;
    ELSE
        RAISE EXCEPTION 'unsupported audit scope' USING ERRCODE='42501';
    END IF;
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'unsupported audit transaction profile' USING ERRCODE='42501';
    END IF;
    PERFORM set_config('lock_timeout','5s',true);
    PERFORM pg_advisory_xact_lock(hashtextextended(p_organization_id,6061));
    IF p_scope_type='workspace' AND NOT audit.workspace_owned(p_organization_id,p_workspace_id) THEN
        RAISE EXCEPTION 'workspace audit ownership unavailable' USING ERRCODE='42501';
    END IF;
    SELECT * INTO existing FROM audit.events WHERE audit_event_id=p_audit_event_id;
    IF FOUND THEN
        IF ROW(existing.schema_version,existing.event_type,existing.occurred_at,
            existing.scope_type,existing.organization_id,existing.workspace_id,existing.action,
            existing.resource_id,existing.resource_kind,existing.resource_revision,existing.outcome,
            existing.reason_code,existing.request_id,existing.correlation_id,existing.execution_id,
            existing.policy_decision_id,existing.classification,existing.changed_field_names,
            existing.attempt_id,existing.destination_id,existing.initiating_principal_id,
            existing.initiating_principal_type,existing.executing_principal_id,
            existing.executing_principal_type,existing.integrity_digest)
          IS DISTINCT FROM
           ROW(p_schema_version,p_event_type,p_occurred_at,
            p_scope_type,p_organization_id,p_workspace_id,p_action,p_resource_id,p_resource_kind,
            p_resource_revision,p_outcome,p_reason_code,p_request_id,p_correlation_id,
            p_execution_id,p_policy_decision_id,p_classification,p_changed_field_names,
            p_attempt_id,p_destination_id,p_initiating_principal_id,p_initiating_principal_type,
            p_executing_principal_id,p_executing_principal_type,p_integrity_digest) THEN
            RAISE EXCEPTION 'conflicting audit identity' USING ERRCODE='23505';
        END IF;
        RETURN QUERY SELECT existing.sequence,existing.previous_digest::text;
        RETURN;
    END IF;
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
        initiating_principal_id,initiating_principal_type,executing_principal_id,
        executing_principal_type,previous_digest,integrity_digest
    ) VALUES (
        p_audit_event_id,p_schema_version,p_event_type,p_occurred_at,NULL,NULL,
        p_scope_type,p_organization_id,p_workspace_id,p_action,p_resource_id,p_resource_kind,
        p_resource_revision,p_outcome,p_reason_code,p_request_id,p_correlation_id,p_execution_id,
        p_policy_decision_id,p_classification,p_changed_field_names,p_attempt_id,p_destination_id,
        'authenticated',p_initiating_principal_id,p_initiating_principal_type,
        p_executing_principal_id,p_executing_principal_type,p_previous_digest,p_integrity_digest
    ) RETURNING sequence INTO seq;
    INSERT INTO audit.outbox (audit_event_id,delivery_state,attempts)
        VALUES (p_audit_event_id,'pending',0);
    RETURN QUERY SELECT seq,p_previous_digest::text;
END $$;
REVOKE ALL ON FUNCTION audit.append_event_v2(varchar,varchar,varchar,timestamptz,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    jsonb,varchar,varchar,varchar,varchar,varchar,varchar,char,char) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.append_event_v2(varchar,varchar,varchar,timestamptz,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    jsonb,varchar,varchar,varchar,varchar,varchar,varchar,char,char) TO eaag_s06_audit;

-- Protected admission: integrity status and versioned append are coordinated under the same
-- organization advisory lock. A known durable block denies new protected secret operations.
CREATE FUNCTION audit.protected_append_v2(
    p_audit_event_id varchar,p_schema_version varchar,p_event_type varchar,p_occurred_at timestamptz,
    p_scope_type varchar,p_organization_id varchar,p_workspace_id varchar,
    p_action varchar,p_resource_id varchar,p_resource_kind varchar,p_resource_revision varchar,
    p_outcome varchar,p_reason_code varchar,p_request_id varchar,p_correlation_id varchar,
    p_execution_id varchar,p_policy_decision_id varchar,p_classification varchar,
    p_changed_field_names jsonb,p_attempt_id varchar,p_destination_id varchar,
    p_initiating_principal_id varchar,p_initiating_principal_type varchar,
    p_executing_principal_id varchar,p_executing_principal_type varchar,
    p_previous_digest char(64),p_integrity_digest char(64)
) RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    -- The existing integrity capability owns scope validation and lock 6061.
    IF audit.integrity_status(p_organization_id) IS DISTINCT FROM 'clear' THEN
        RETURN;
    END IF;
    RETURN QUERY SELECT * FROM audit.append_event_v2(
        p_audit_event_id,p_schema_version,p_event_type,p_occurred_at,p_scope_type,
        p_organization_id,p_workspace_id,p_action,p_resource_id,p_resource_kind,p_resource_revision,
        p_outcome,p_reason_code,p_request_id,p_correlation_id,p_execution_id,p_policy_decision_id,
        p_classification,p_changed_field_names,p_attempt_id,p_destination_id,
        p_initiating_principal_id,p_initiating_principal_type,p_executing_principal_id,
        p_executing_principal_type,p_previous_digest,p_integrity_digest);
END $$;
REVOKE ALL ON FUNCTION audit.protected_append_v2(varchar,varchar,varchar,timestamptz,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    jsonb,varchar,varchar,varchar,varchar,varchar,varchar,char,char) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.protected_append_v2(varchar,varchar,varchar,timestamptz,varchar,varchar,
    varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,varchar,
    jsonb,varchar,varchar,varchar,varchar,varchar,varchar,char,char) TO eaag_s06_audit;

RESET ROLE;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_reader,eaag_s06_audit_writer;
