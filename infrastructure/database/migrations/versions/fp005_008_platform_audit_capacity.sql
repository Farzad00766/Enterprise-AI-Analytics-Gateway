-- Forward-only Option D platform Audit capacity evolution after fp005_007.
-- No historical event, digest, outbox row or migration source is rewritten.
-- Removes the permanent 4096-event platform lifetime ceiling and adds an
-- authoritative chain-state coordination row, bounded keyset history pages and
-- incremental verification support while preserving locking, RLS, atomicity and
-- the existing canonical digest/chain format. Advanced archival is deferred.

DO $$
DECLARE
 ledger text;
BEGIN
 IF to_regclass('audit.events') IS NULL OR to_regclass('audit.outbox') IS NULL
  OR to_regclass('s02_migrations.alembic_version') IS NULL THEN
  RAISE EXCEPTION 'platform audit capacity predecessor schema unavailable' USING ERRCODE='23514';
 END IF;
 SELECT version_num INTO ledger FROM s02_migrations.alembic_version;
 IF ledger IS DISTINCT FROM 'fp005_007' THEN
  RAISE EXCEPTION 'platform audit capacity predecessor mismatch' USING ERRCODE='23514';
 END IF;
 IF to_regprocedure(
  'audit.fp004_append_identity(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)'
 ) IS NULL
  OR to_regprocedure(
  'audit.fp004_platform_history()'
 ) IS NULL
  OR to_regprocedure(
  'audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)'
 ) IS NULL
  OR to_regprocedure(
  'governance.fp005_append_execution_audit(text,timestamptz,text,text,text,text,text,text,text,text)'
 ) IS NULL THEN
  RAISE EXCEPTION 'required platform audit capability unavailable' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_s06_audit_writer'
  AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit)
  OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_s03_identity'
  AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit)
  OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_fp005_execution_owner'
  AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit)
  OR NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_s02_owner'
  AND NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit) THEN
  RAISE EXCEPTION 'required platform audit role envelope unavailable' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.fp004_append_identity(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)'::regprocedure
   AND p.prosecdef AND r.rolname='eaag_s06_audit_writer'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])
  OR NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.fp004_platform_history()'::regprocedure
   AND p.prosecdef AND r.rolname='eaag_s06_audit_writer'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])
  OR NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)'::regprocedure
   AND NOT p.prosecdef AND r.rolname='eaag_s02_owner'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])
  OR NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='governance.fp005_append_execution_audit(text,timestamptz,text,text,text,text,text,text,text,text)'::regprocedure
   AND p.prosecdef AND r.rolname='eaag_fp005_execution_owner'
   AND p.proconfig @> ARRAY['search_path=pg_catalog']) THEN
  RAISE EXCEPTION 'platform audit migration envelope drift' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='audit' AND c.relname='events' AND c.relkind='r' AND c.relrowsecurity)
  OR NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='audit' AND c.relname='outbox' AND c.relkind='r' AND c.relrowsecurity) THEN
  RAISE EXCEPTION 'platform audit storage envelope drift' USING ERRCODE='23514';
 END IF;
 IF to_regclass('audit.platform_chain_state') IS NOT NULL
  OR to_regclass('audit.audit_platform_sequence') IS NOT NULL THEN
  RAISE EXCEPTION 'platform audit capacity object already exists' USING ERRCODE='23514';
 END IF;
END $$;

-- Justified by bounded platform keyset pagination and authoritative head lookup.
CREATE INDEX audit_platform_sequence ON audit.events(sequence)
 WHERE scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL;

-- Single authoritative coordination/head row. Updated atomically in the same
-- transaction as every authorized canonical platform event insert. It is not a
-- replacement for canonical event storage; migration and target verification
-- prove it matches the latest canonical platform event.
CREATE TABLE audit.platform_chain_state (
 singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
 head_sequence bigint,
 head_digest char(64),
 version bigint NOT NULL DEFAULT 0 CHECK (version>=0),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 CHECK ((head_sequence IS NULL) = (head_digest IS NULL)),
 CHECK (head_sequence IS NULL OR head_sequence>0),
 CHECK (head_digest IS NULL OR head_digest ~ '^[0-9a-f]{64}$'),
 CHECK (isfinite(updated_at))
);
ALTER TABLE audit.platform_chain_state OWNER TO eaag_s02_owner;
ALTER TABLE audit.platform_chain_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit.platform_chain_state FORCE ROW LEVEL SECURITY;
CREATE POLICY platform_chain_state_writer ON audit.platform_chain_state
 FOR ALL TO eaag_s06_audit_writer USING (singleton) WITH CHECK (singleton);
REVOKE ALL ON audit.platform_chain_state FROM PUBLIC;
GRANT SELECT,UPDATE ON audit.platform_chain_state TO eaag_s06_audit_writer;

CREATE FUNCTION audit.fp005_platform_chain_lock()
RETURNS TABLE(head_sequence bigint,head_digest text)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE state audit.platform_chain_state%ROWTYPE;
BEGIN
 SELECT * INTO state FROM audit.platform_chain_state WHERE singleton FOR UPDATE;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'platform audit coordination unavailable' USING ERRCODE='55000';
 END IF;
 RETURN QUERY SELECT state.head_sequence,state.head_digest::text;
END $$;
ALTER FUNCTION audit.fp005_platform_chain_lock() OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp005_platform_chain_lock() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp005_platform_chain_lock()
 TO eaag_s03_identity,eaag_fp005_execution_owner;

CREATE FUNCTION audit.fp005_platform_chain_advance(
 p_sequence bigint,p_previous text,p_digest text)
RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE affected integer;
BEGIN
 IF p_sequence IS NULL OR p_sequence<1
  OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
  OR (p_previous IS NOT NULL AND p_previous !~ '^[0-9a-f]{64}$') THEN
  RAISE EXCEPTION 'invalid platform audit chain advance' USING ERRCODE='23514';
 END IF;
 UPDATE audit.platform_chain_state
  SET head_sequence=p_sequence,head_digest=p_digest,version=version+1,
      updated_at=clock_timestamp()
  WHERE singleton
   AND p_previous IS NOT DISTINCT FROM head_digest::text
   AND (head_sequence IS NULL OR p_sequence>head_sequence);
 GET DIAGNOSTICS affected=ROW_COUNT;
 IF affected<>1 THEN
  RAISE EXCEPTION 'stale platform audit chain head' USING ERRCODE='40001';
 END IF;
 RETURN true;
END $$;
ALTER FUNCTION audit.fp005_platform_chain_advance(bigint,text,text)
 OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp005_platform_chain_advance(bigint,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp005_platform_chain_advance(bigint,text,text)
 TO eaag_fp005_execution_owner;

-- Initialize the coordination row from the already-committed canonical head.
-- No historical row is inserted, updated or removed.
INSERT INTO audit.platform_chain_state(singleton,head_sequence,head_digest,version)
 SELECT true,e.sequence,e.integrity_digest,1
 FROM audit.events e
 WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
 ORDER BY e.sequence DESC LIMIT 1;
INSERT INTO audit.platform_chain_state(singleton,head_sequence,head_digest,version)
 SELECT true,NULL,NULL,0
 WHERE NOT EXISTS(SELECT 1 FROM audit.platform_chain_state);

-- Authoritative bounded history boundary and keyset page contract. Full history
-- cannot be obtained through either function: callers iterate bounded pages.
CREATE FUNCTION audit.fp005_platform_history_bound()
RETURNS TABLE(upper_sequence bigint,upper_digest text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE head_seq bigint; head_hash char(64); latest_seq bigint; latest_hash char(64);
BEGIN
 IF session_user<>'eaag_s03_identity'
  OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'platform audit history capability denied' USING ERRCODE='42501';
 END IF;
 SELECT state.head_sequence,state.head_digest INTO head_seq,head_hash
  FROM audit.platform_chain_state state WHERE state.singleton;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'platform audit chain anchor unavailable' USING ERRCODE='23514';
 END IF;
 SELECT e.sequence,e.integrity_digest INTO latest_seq,latest_hash
  FROM audit.events e
  WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
  ORDER BY e.sequence DESC LIMIT 1;
 IF latest_seq IS DISTINCT FROM head_seq OR latest_hash IS DISTINCT FROM head_hash THEN
  RAISE EXCEPTION 'platform audit chain anchor unavailable' USING ERRCODE='23514';
 END IF;
 RETURN QUERY SELECT coalesce(head_seq,0)::bigint,head_hash::text;
END $$;
ALTER FUNCTION audit.fp005_platform_history_bound()
 OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp005_platform_history_bound() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp005_platform_history_bound() TO eaag_s03_identity;

CREATE FUNCTION audit.fp005_platform_history_page(
 p_after bigint,p_limit integer,p_upper bigint)
RETURNS TABLE(
 sequence bigint,audit_event_id varchar,schema_version varchar,event_type varchar,
 occurred_at timestamptz,principal_id varchar,principal_type varchar,scope_type varchar,
 organization_id varchar,workspace_id varchar,action varchar,resource_id varchar,
 resource_kind varchar,resource_revision varchar,outcome varchar,reason_code varchar,
 request_id varchar,correlation_id varchar,execution_id varchar,policy_decision_id varchar,
 classification varchar,changed_field_names jsonb,attempt_id varchar,destination_id varchar,
 actor_resolution varchar,previous_digest char(64),integrity_digest char(64),
 initiating_principal_id varchar,initiating_principal_type varchar,
 executing_principal_id varchar,executing_principal_type varchar,
 page_upper bigint,page_has_more boolean)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE boundary bigint; matched integer; has_more boolean:=false;
BEGIN
 IF session_user<>'eaag_s03_identity'
  OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'platform audit history capability denied' USING ERRCODE='42501';
 END IF;
 IF p_after IS NULL OR p_after<0 OR p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 64
  OR p_upper IS NULL OR p_upper<0 OR p_after>p_upper THEN
  RAISE EXCEPTION 'invalid platform audit history bounds' USING ERRCODE='23514';
 END IF;
 SELECT state.head_sequence INTO boundary
  FROM audit.platform_chain_state state WHERE state.singleton;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'platform audit chain anchor unavailable' USING ERRCODE='23514';
 END IF;
 IF boundary IS NULL THEN
  IF p_upper<>0 OR p_after<>0 OR EXISTS(SELECT 1 FROM audit.events e
   WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL) THEN
   RAISE EXCEPTION 'invalid platform audit history boundary' USING ERRCODE='23514';
  END IF;
  RETURN;
 END IF;
 IF p_upper>boundary THEN
  RAISE EXCEPTION 'invalid platform audit history boundary' USING ERRCODE='23514';
 END IF;
 SELECT count(*) INTO matched FROM (
  SELECT 1 FROM audit.events e
  WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
   AND e.sequence>p_after AND e.sequence<=p_upper
  ORDER BY e.sequence LIMIT p_limit+1
 ) bounded;
 has_more:=matched>p_limit;
 IF EXISTS(
  SELECT 1 FROM (
   SELECT e.audit_event_id FROM audit.events e
   WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
    AND e.sequence>p_after AND e.sequence<=p_upper
   ORDER BY e.sequence LIMIT p_limit
  ) page
  LEFT JOIN audit.outbox o ON o.audit_event_id=page.audit_event_id
  WHERE o.audit_event_id IS NULL OR o.delivery_state<>'pending'
   OR o.attempts<>0 OR o.claim_id IS NOT NULL
 ) THEN
  RAISE EXCEPTION 'platform audit outbox integrity unavailable' USING ERRCODE='23514';
 END IF;
 RETURN QUERY SELECT e.sequence,e.audit_event_id,e.schema_version,e.event_type,
  e.occurred_at,e.principal_id,e.principal_type,e.scope_type,e.organization_id,
  e.workspace_id,e.action,e.resource_id,e.resource_kind,e.resource_revision,e.outcome,
  e.reason_code,e.request_id,e.correlation_id,e.execution_id,e.policy_decision_id,
  e.classification,e.changed_field_names,e.attempt_id,e.destination_id,e.actor_resolution,
  e.previous_digest,e.integrity_digest,e.initiating_principal_id,
  e.initiating_principal_type,e.executing_principal_id,e.executing_principal_type,
  p_upper,has_more
  FROM audit.events e
  WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
   AND e.sequence>p_after AND e.sequence<=p_upper
  ORDER BY e.sequence LIMIT p_limit;
END $$;
ALTER FUNCTION audit.fp005_platform_history_page(bigint,integer,bigint)
 OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp005_platform_history_page(bigint,integer,bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp005_platform_history_page(bigint,integer,bigint)
 TO eaag_s03_identity;

-- Retire the unbounded legacy full-history API on the evolved FP005 branch.
-- The original FP004 branch remains at fp004_002 and keeps its historical API.
CREATE OR REPLACE FUNCTION audit.fp004_platform_history()
RETURNS SETOF audit.events LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 RAISE EXCEPTION 'bounded platform audit history required' USING ERRCODE='42501';
END $$;
ALTER FUNCTION audit.fp004_platform_history() OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp004_platform_history() FROM PUBLIC,eaag_s03_identity;

-- Scalable canonical Identity writer: identical validation, digest, chain and
-- outbox semantics; permanent lifetime count ceiling removed; stale-head and
-- concurrent-update protection provided by the authoritative chain-state row.
CREATE OR REPLACE FUNCTION audit.fp004_append_identity(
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
 SELECT state.head_digest::text INTO head
  FROM audit.fp005_platform_chain_lock() state;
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
 PERFORM audit.fp005_platform_chain_advance(seq,p_previous,p_digest);
 RETURN QUERY SELECT seq,p_previous;
END $$;
ALTER FUNCTION audit.fp004_append_identity(text,text,timestamptz,text,text,text,
 text,text,text,text,text,text,text) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.fp004_append_identity(text,text,timestamptz,text,text,text,
 text,text,text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.fp004_append_identity(text,text,timestamptz,text,text,text,
 text,text,text,text,text,text,text) TO eaag_s03_identity;

-- Scalable canonical Management writer: same validation and least-privilege
-- invoker boundary; authoritative chain state replaces the lifetime 4096 count.
CREATE OR REPLACE FUNCTION audit.fp005_append_management(
 p_id text,p_type text,p_occurred timestamptz,p_principal text,p_principal_type text,
 p_action text,p_outcome text,p_reason text,p_request text,p_correlation text,
 p_resolution text,p_resource text,p_kind text,p_revision text,p_previous text,p_digest text)
RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE head text; seq bigint; old audit.events%ROWTYPE; value text;
BEGIN
 IF current_setting('transaction_isolation') NOT IN ('read committed','serializable') THEN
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
 SELECT state.head_digest::text INTO head
  FROM audit.fp005_platform_chain_lock() state;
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
 PERFORM audit.fp005_platform_chain_advance(seq,p_previous,p_digest);
 RETURN QUERY SELECT seq,p_previous;
END $$;
ALTER FUNCTION audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) FROM PUBLIC,eaag_s03_identity;
GRANT EXECUTE ON FUNCTION audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) TO eaag_fp005_execution_owner;

-- Authoritative resumed SECURITY DEFINER execution audit helper. It reads the
-- chain head from the coordinated state row instead of an unbounded scan.
CREATE OR REPLACE FUNCTION governance.fp005_append_execution_audit(
 p_event_id text,p_occurred timestamptz,p_principal text,p_action text,p_request text,
 p_correlation text,p_resource text,p_kind text,p_revision text,p_digest text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE previous text; accepted record; kind_event text;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_user<>'eaag_fp005_execution_owner'
  OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'execution audit boundary denied' USING ERRCODE='42501';
 END IF;
 kind_event:=CASE WHEN p_action LIKE 'organization.%' THEN 'organization-change'
  ELSE 'workspace-change' END;
 SELECT state.head_digest::text INTO previous
  FROM audit.fp005_platform_chain_lock() state;
 SELECT * INTO accepted FROM audit.fp005_append_management(
  p_event_id,kind_event,p_occurred,p_principal,'human-user',p_action,'succeeded',
  'controlled-management',p_request,p_correlation,'authenticated',
  p_resource,p_kind,p_revision,previous,p_digest);
 RETURN accepted.accepted_sequence;
END $$;
ALTER FUNCTION governance.fp005_append_execution_audit(
 text,timestamptz,text,text,text,text,text,text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_append_execution_audit(
 text,timestamptz,text,text,text,text,text,text,text,text) FROM PUBLIC;

-- Readiness predicate: preserve prior checks and add the evolved Audit envelope.
CREATE OR REPLACE FUNCTION organization.fp005_management_allowed()
RETURNS boolean LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='governance' AND c.relname IN
   ('fp005_management_approvals','fp005_management_intents')
   AND c.relkind='r' AND c.relrowsecurity AND c.relforcerowsecurity)<>2 THEN
  RETURN false;
 END IF;
 IF (SELECT count(*) FROM pg_roles r WHERE r.rolname='eaag_fp005_approval_owner'
   AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolinherit)
   <>1
  OR (SELECT count(*) FROM pg_roles r WHERE r.rolname='eaag_fp005_execution_owner'
   AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolinherit)
   <>1
  OR EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
   WHERE r.rolname IN ('eaag_fp005_approval_owner','eaag_fp005_execution_owner',
    'eaag_fp005_management','eaag_fp005_operator')) THEN
  RETURN false;
 END IF;
 IF (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.pronamespace='governance'::regnamespace
   AND p.proname IN ('fp005_issue_management_approval_bound',
    'fp005_begin_management_execution')
   AND p.prosecdef AND r.rolname='eaag_fp005_approval_owner'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>2
  OR (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
   WHERE p.pronamespace='governance'::regnamespace
    AND p.proname IN ('fp005_execute_organization_create',
     'fp005_execute_organization_update','fp005_execute_workspace_create',
     'fp005_execute_workspace_update')
    AND p.prosecdef AND r.rolname='eaag_fp005_execution_owner'
    AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>4 THEN
  RETURN false;
 END IF;
 IF EXISTS(SELECT 1 FROM pg_proc p
  WHERE p.pronamespace IN ('governance'::regnamespace,'audit'::regnamespace)
   AND ((p.pronamespace='governance'::regnamespace AND p.proname IN (
     'fp005_issue_management_approval_bound','fp005_begin_management_execution',
     'fp005_execute_organization_create','fp005_execute_organization_update',
     'fp005_execute_workspace_create','fp005_execute_workspace_update'))
    OR (p.pronamespace='audit'::regnamespace AND p.proname IN (
     'fp005_append_management','fp005_platform_chain_lock',
     'fp005_platform_chain_advance','fp005_platform_history_bound',
     'fp005_platform_history_page')))
   AND EXISTS(SELECT 1 FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
    WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) THEN
  RETURN false;
 END IF;
 IF (SELECT count(*) FROM pg_proc p JOIN pg_roles g
   ON g.rolname='eaag_fp005_management'
   CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.pronamespace='governance'::regnamespace AND p.proname IN (
   'fp005_execute_organization_create','fp005_execute_organization_update',
   'fp005_execute_workspace_create','fp005_execute_workspace_update')
   AND a.grantee=g.oid AND a.privilege_type='EXECUTE')<>4 THEN
  RETURN false;
 END IF;
 IF EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles g
   ON g.rolname='eaag_fp005_management'
   CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.pronamespace IN ('governance'::regnamespace,'audit'::regnamespace)
   AND p.proname IN ('fp005_issue_management_approval_bound',
    'fp005_begin_management_execution','fp005_consume_management_approval',
    'fp005_append_management')
   AND a.grantee=g.oid AND a.privilege_type='EXECUTE') THEN
  RETURN false;
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles g
   ON g.rolname='eaag_fp005_operator'
   CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.pronamespace='governance'::regnamespace
   AND p.proname='fp005_issue_management_approval_bound'
   AND a.grantee=g.oid AND a.privilege_type='EXECUTE')
  OR EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles g
   ON g.rolname='eaag_fp005_operator'
   CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.pronamespace='governance'::regnamespace
   AND p.proname='fp005_execute_organization_create'
   AND a.grantee=g.oid AND a.privilege_type='EXECUTE') THEN
  RETURN false;
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
   JOIN pg_roles r ON r.oid=c.relowner
  WHERE n.nspname='audit' AND c.relname='platform_chain_state' AND c.relkind='r'
   AND c.relrowsecurity AND c.relforcerowsecurity AND r.rolname='eaag_s02_owner')
  OR (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.pronamespace='audit'::regnamespace
   AND p.proname IN ('fp005_platform_chain_lock','fp005_platform_chain_advance',
    'fp005_platform_history_bound','fp005_platform_history_page')
   AND p.prosecdef AND r.rolname='eaag_s06_audit_writer'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>4 THEN
  RETURN false;
 END IF;
 IF has_function_privilege('eaag_s03_identity',
   'audit.fp004_platform_history()','EXECUTE') THEN
  RETURN false;
 END IF;
 IF NOT has_function_privilege('eaag_s03_identity',
   'audit.fp005_platform_history_bound()','EXECUTE')
  OR NOT has_function_privilege('eaag_s03_identity',
   'audit.fp005_platform_history_page(bigint,integer,bigint)','EXECUTE')
  OR NOT has_function_privilege('eaag_s03_identity',
   'audit.fp005_platform_chain_lock()','EXECUTE')
  OR NOT has_function_privilege('eaag_fp005_execution_owner',
   'audit.fp005_platform_chain_lock()','EXECUTE')
  OR NOT has_function_privilege('eaag_fp005_execution_owner',
   'audit.fp005_platform_chain_advance(bigint,text,text)','EXECUTE') THEN
  RETURN false;
 END IF;
 RETURN true;
END $$;
ALTER FUNCTION organization.fp005_management_allowed() OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION organization.fp005_management_allowed() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.fp005_management_allowed() TO eaag_s03_identity;

DO $$
DECLARE state audit.platform_chain_state%ROWTYPE; latest_seq bigint; latest_hash char(64);
BEGIN
 SELECT * INTO state FROM audit.platform_chain_state WHERE singleton;
 SELECT e.sequence,e.integrity_digest INTO latest_seq,latest_hash
  FROM audit.events e
  WHERE e.scope_type='platform' AND e.organization_id IS NULL AND e.workspace_id IS NULL
  ORDER BY e.sequence DESC LIMIT 1;
 IF state.singleton IS DISTINCT FROM true
  OR state.head_sequence IS DISTINCT FROM latest_seq
  OR state.head_digest IS DISTINCT FROM latest_hash THEN
  RAISE EXCEPTION 'platform audit chain state initialization mismatch' USING ERRCODE='23514';
 END IF;
 IF (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.fp004_append_identity(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)'::regprocedure
   AND p.prosecdef AND r.rolname='eaag_s06_audit_writer'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>1
  OR (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)'::regprocedure
   AND NOT p.prosecdef AND r.rolname='eaag_s02_owner'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>1
  OR (SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='governance.fp005_append_execution_audit(text,timestamptz,text,text,text,text,text,text,text,text)'::regprocedure
   AND p.prosecdef AND r.rolname='eaag_fp005_execution_owner'
   AND p.proconfig @> ARRAY['search_path=pg_catalog'])<>1 THEN
  RAISE EXCEPTION 'platform audit capacity function postcondition failed' USING ERRCODE='23514';
 END IF;
END $$;
