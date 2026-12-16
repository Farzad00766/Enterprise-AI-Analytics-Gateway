-- Additive platform partition in the SAME canonical event/outbox store.
-- No historical row/digest/function is rewritten. No tenant/dummy-org attribution.
ALTER TABLE audit.events DROP CONSTRAINT audit_scope_check;
ALTER TABLE audit.events ADD CONSTRAINT audit_scope_check CHECK (
 (scope_type='organization' AND organization_id IS NOT NULL AND workspace_id IS NULL)
 OR (scope_type='workspace' AND organization_id IS NOT NULL AND workspace_id IS NOT NULL)
 OR (scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL));

-- The existing NOLOGIN writer remains subject to RLS, not a table owner.
-- Organization entrypoints still reject platform scope. Only Identity may call
-- the new closed entrypoints; existing organization grants are not broadened.
CREATE POLICY fp004_platform_writer_read ON audit.events FOR SELECT
 TO eaag_s06_audit_writer USING(scope_type='platform' AND organization_id IS NULL);
CREATE POLICY fp004_platform_writer_insert ON audit.events FOR INSERT
 TO eaag_s06_audit_writer WITH CHECK(scope_type='platform' AND organization_id IS NULL
 AND workspace_id IS NULL AND schema_version='v1alpha1'
 AND event_type IN ('authentication','resource-read'));
CREATE POLICY fp004_platform_outbox_read ON audit.outbox FOR SELECT
 TO eaag_s06_audit_writer USING(EXISTS(
 SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
 AND e.scope_type='platform' AND e.organization_id IS NULL));
CREATE POLICY fp004_platform_outbox_insert ON audit.outbox FOR INSERT
 TO eaag_s06_audit_writer WITH CHECK(delivery_state='pending' AND attempts=0 AND EXISTS(
 SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
 AND e.scope_type='platform' AND e.organization_id IS NULL));

GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_writer;
SET LOCAL ROLE eaag_s06_audit_writer;
CREATE FUNCTION audit.fp004_platform_history()
RETURNS SETOF audit.events LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF session_user<>'eaag_s03_identity' OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'platform audit capability denied' USING ERRCODE='42501';
 END IF;
 -- Identity operations take this same installation lock first, including readers.
 PERFORM pg_advisory_xact_lock(310016);
 IF (SELECT count(*) FROM audit.events WHERE scope_type='platform')>4096 THEN
  RAISE EXCEPTION 'platform audit history capacity' USING ERRCODE='53000';
 END IF;
 RETURN QUERY SELECT * FROM audit.events WHERE scope_type='platform'
 AND organization_id IS NULL ORDER BY sequence;
END $$;

CREATE FUNCTION audit.fp004_append_identity(
 p_id text,p_type text,p_occurred timestamptz,p_principal text,p_principal_type text,
 p_action text,p_outcome text,p_reason text,p_request text,p_correlation text,
 p_resolution text,p_previous text,p_digest text)
RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE head text; seq bigint; old audit.events%ROWTYPE; value text;
BEGIN
 IF session_user<>'eaag_s03_identity' OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'platform audit capability denied' USING ERRCODE='42501';
 END IF;
 IF p_action IS NULL OR p_action NOT IN (
  'identity.bootstrap.arm','identity.security.admission','identity.bootstrap.complete',
  'identity.create','identity.login.admission','identity.login','identity.session.create',
  'identity.session.revoke','identity.password.change','identity.disable',
  'identity.read-self','identity.http.denial') THEN
  RAISE EXCEPTION 'unsupported identity audit action' USING ERRCODE='42501';
 END IF;
 IF p_type IS DISTINCT FROM (CASE WHEN p_action='identity.read-self'
  THEN 'resource-read' ELSE 'authentication' END)
  OR p_reason IS DISTINCT FROM 'controlled-identity'
  OR p_outcome IS NULL OR p_outcome NOT IN ('succeeded','denied') THEN
  RAISE EXCEPTION 'invalid platform audit event' USING ERRCODE='23514';
 END IF;
 FOREACH value IN ARRAY ARRAY[p_id,p_action,p_reason,p_request,p_correlation] LOOP
  IF value IS NULL OR value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid audit identifier' USING ERRCODE='23514';
  END IF;
 END LOOP;
 IF p_resolution='authenticated' THEN
  IF p_principal IS NULL OR p_principal !~ '^[a-z][a-z0-9._-]{0,127}$'
   OR p_principal_type IS NULL OR p_principal_type NOT IN ('human-user','runtime-identity') THEN
   RAISE EXCEPTION 'invalid audit actor' USING ERRCODE='23514';
  END IF;
  IF p_principal_type='runtime-identity' AND p_principal<>'fp004-local-executor' THEN
   RAISE EXCEPTION 'invalid runtime actor' USING ERRCODE='23514';
  END IF;
 ELSIF p_resolution='unresolved' THEN
  IF p_principal IS NOT NULL OR p_principal_type IS NOT NULL OR p_outcome<>'denied'
   OR p_type<>'authentication' THEN
   RAISE EXCEPTION 'invalid unresolved actor' USING ERRCODE='23514';
  END IF;
 ELSE
  RAISE EXCEPTION 'invalid actor resolution' USING ERRCODE='23514';
 END IF;
 IF p_occurred IS NULL OR NOT isfinite(p_occurred)
  OR p_occurred<'0001-01-01 UTC'::timestamptz OR p_occurred>='10000-01-01 UTC'::timestamptz
  OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
  OR (p_previous IS NOT NULL AND p_previous !~ '^[0-9a-f]{64}$') THEN
  RAISE EXCEPTION 'invalid audit time or digest' USING ERRCODE='23514';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 SELECT * INTO old FROM audit.events WHERE audit_event_id=p_id;
 IF FOUND THEN
  IF ROW(old.schema_version,old.event_type,old.occurred_at,old.principal_id,old.principal_type,
    old.scope_type,old.action,old.outcome,old.reason_code,old.request_id,old.correlation_id,
    old.actor_resolution,old.integrity_digest)
   IS DISTINCT FROM ROW('v1alpha1',p_type,p_occurred,p_principal,p_principal_type,
    'platform',p_action,p_outcome,p_reason,p_request,p_correlation,p_resolution,p_digest) THEN
   RAISE EXCEPTION 'conflicting audit identity' USING ERRCODE='23505';
  END IF;
  RETURN QUERY SELECT old.sequence,old.previous_digest::text;
  RETURN;
 END IF;
 IF (SELECT count(*) FROM audit.events WHERE scope_type='platform')>=4096 THEN
  RAISE EXCEPTION 'platform audit capacity exhausted' USING ERRCODE='53000';
 END IF;
 SELECT integrity_digest INTO head FROM audit.events WHERE scope_type='platform'
  ORDER BY sequence DESC LIMIT 1;
 IF p_previous IS DISTINCT FROM head THEN
  RAISE EXCEPTION 'stale platform audit chain head' USING ERRCODE='40001';
 END IF;
 INSERT INTO audit.events(audit_event_id,schema_version,event_type,occurred_at,
  principal_id,principal_type,scope_type,action,outcome,reason_code,request_id,correlation_id,
  classification,changed_field_names,actor_resolution,previous_digest,integrity_digest)
 VALUES(p_id,'v1alpha1',p_type,p_occurred,p_principal,p_principal_type,'platform',
  p_action,p_outcome,p_reason,p_request,p_correlation,'internal','[]'::jsonb,
  p_resolution,p_previous,p_digest) RETURNING sequence INTO seq;
 INSERT INTO audit.outbox(audit_event_id) VALUES(p_id);
 RETURN QUERY SELECT seq,p_previous;
END $$;
REVOKE ALL ON FUNCTION audit.fp004_platform_history() FROM PUBLIC;
REVOKE ALL ON FUNCTION audit.fp004_append_identity(text,text,timestamptz,text,text,text,
 text,text,text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp004_platform_history() TO eaag_s03_identity;
GRANT EXECUTE ON FUNCTION audit.fp004_append_identity(text,text,timestamptz,text,text,text,
 text,text,text,text,text,text,text) TO eaag_s03_identity;
RESET ROLE;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_writer;
GRANT USAGE ON SCHEMA audit TO eaag_s03_identity;
