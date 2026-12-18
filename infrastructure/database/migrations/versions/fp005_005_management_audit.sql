-- Same canonical audit.events/outbox, no parallel store or event schema.
-- Private SECURITY INVOKER primitive. No runtime EXECUTE or RLS expansion.
CREATE FUNCTION audit.fp005_append_management(
 p_id text,p_type text,p_occurred timestamptz,p_principal text,p_principal_type text,
 p_action text,p_outcome text,p_reason text,p_request text,p_correlation text,
 p_resolution text,p_resource text,p_kind text,p_revision text,p_previous text,p_digest text)
RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE head text; seq bigint; old audit.events%ROWTYPE; value text;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'management audit isolation denied' USING ERRCODE='42501';
 END IF;
 IF p_action IS NULL OR p_action NOT IN (
  'organization.create','organization.update','organization.settings.update',
  'organization.suspend','organization.reactivate','organization.initial-administration',
  'workspace.create','workspace.update','workspace.settings.update',
  'workspace.suspend','workspace.reactivate','identity.http.denial')
  OR p_outcome IS NULL OR p_outcome NOT IN ('succeeded','denied','failed')
  OR p_type IS NULL OR p_type NOT IN (
   'organization-change','workspace-change','authorization-denied','authentication') THEN
  RAISE EXCEPTION 'management audit action denied' USING ERRCODE='42501';
 END IF;
 IF p_outcome='denied' AND (p_type IS DISTINCT FROM
  (CASE WHEN p_resolution='unresolved' THEN 'authentication' ELSE 'authorization-denied' END)
  OR p_resource IS NOT NULL OR p_kind IS NOT NULL OR p_revision IS NOT NULL) THEN
  RAISE EXCEPTION 'denial metadata rejected' USING ERRCODE='23514';
 END IF;
 IF p_outcome<>'denied' AND p_type IS DISTINCT FROM
  (CASE WHEN p_action='identity.http.denial' THEN 'authentication'
       WHEN p_action LIKE 'organization.%' THEN 'organization-change'
       ELSE 'workspace-change' END) THEN
  RAISE EXCEPTION 'audit type mismatch' USING ERRCODE='23514';
 END IF;
 FOREACH value IN ARRAY ARRAY[p_id,p_action,p_reason,p_request,p_correlation] LOOP
  IF value IS NULL OR value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid audit identifier' USING ERRCODE='23514';
  END IF;
 END LOOP;
 FOREACH value IN ARRAY ARRAY[p_principal,p_resource,p_revision] LOOP
  IF value IS NOT NULL AND value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid audit reference' USING ERRCODE='23514';
  END IF;
 END LOOP;
 IF p_resolution='authenticated' THEN
  IF p_principal IS NULL OR p_principal_type IS DISTINCT FROM 'human-user' THEN
   RAISE EXCEPTION 'invalid actor' USING ERRCODE='23514';
  END IF;
 ELSIF p_resolution='unresolved' THEN
  IF p_principal IS NOT NULL OR p_principal_type IS NOT NULL
   OR p_action<>'identity.http.denial' OR p_type<>'authentication'
   OR p_outcome NOT IN ('denied','failed') THEN
   RAISE EXCEPTION 'unresolved actor rejected' USING ERRCODE='23514';
  END IF;
 ELSE
  RAISE EXCEPTION 'actor resolution rejected' USING ERRCODE='23514';
 END IF;
 IF (p_resource IS NULL AND (p_kind IS NOT NULL OR p_revision IS NOT NULL))
  OR (p_resource IS NOT NULL AND (
   p_kind IS NULL OR p_kind NOT IN ('platform','organization','workspace','principal'))) THEN
  RAISE EXCEPTION 'invalid resource' USING ERRCODE='23514';
 END IF;
 IF p_occurred IS NULL OR NOT isfinite(p_occurred)
  OR p_occurred<'0001-01-01 UTC'::timestamptz OR p_occurred>='10000-01-01 UTC'::timestamptz
  OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
  OR (p_previous IS NOT NULL AND p_previous !~ '^[0-9a-f]{64}$') THEN
  RAISE EXCEPTION 'invalid audit integrity metadata' USING ERRCODE='23514';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 SELECT * INTO old FROM audit.events WHERE audit_event_id=p_id;
 IF FOUND THEN
  IF ROW(old.schema_version,old.event_type,old.occurred_at,old.principal_id,old.principal_type,
    old.scope_type,old.action,old.outcome,old.reason_code,old.request_id,old.correlation_id,
    old.actor_resolution,old.resource_id,old.resource_kind,old.resource_revision,old.integrity_digest)
   IS DISTINCT FROM ROW('v1alpha1',p_type,p_occurred,p_principal,p_principal_type,
    'platform',p_action,p_outcome,p_reason,p_request,p_correlation,p_resolution,
    p_resource,p_kind,p_revision,p_digest) THEN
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
  RAISE EXCEPTION 'stale platform audit head' USING ERRCODE='40001';
 END IF;
 INSERT INTO audit.events(audit_event_id,schema_version,event_type,occurred_at,
  principal_id,principal_type,scope_type,action,outcome,reason_code,request_id,correlation_id,
  classification,changed_field_names,actor_resolution,resource_id,resource_kind,resource_revision,
  previous_digest,integrity_digest)
 VALUES(p_id,'v1alpha1',p_type,p_occurred,p_principal,p_principal_type,'platform',
  p_action,p_outcome,p_reason,p_request,p_correlation,'internal','[]'::jsonb,
  p_resolution,p_resource,p_kind,p_revision,p_previous,p_digest) RETURNING sequence INTO seq;
 INSERT INTO audit.outbox(audit_event_id) VALUES(p_id);
 RETURN QUERY SELECT seq,p_previous;
END $$;
ALTER FUNCTION audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) FROM PUBLIC,eaag_s03_identity;
