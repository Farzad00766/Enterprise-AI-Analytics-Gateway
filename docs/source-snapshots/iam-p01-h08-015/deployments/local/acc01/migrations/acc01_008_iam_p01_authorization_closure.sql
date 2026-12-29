-- H08 consolidated successor; Owner-approved per-organization MVCC fence.
-- Caller owns the transaction and exact 007->008 ledger transition.
DO $predecessor$
BEGIN
 IF (SELECT count(*) FROM s02_migrations.alembic_version)<>1
 OR (SELECT version_num FROM s02_migrations.alembic_version)<>'acc01_007'
 OR to_regclass('audit.iam_p01_integrity_fences') IS NOT NULL
 OR to_regprocedure('audit.iam_p01_integrity_status_serializable(text)') IS NOT NULL
 OR NOT EXISTS(SELECT 1 FROM pg_proc p WHERE p.oid=
  'organization.valid_identifier(text)'::regprocedure AND NOT p.prosecdef)
 OR NOT EXISTS(SELECT 1 FROM pg_proc p WHERE p.oid=
  'organization.valid_timezone(text)'::regprocedure AND NOT p.prosecdef)
 OR NOT has_function_privilege('eaag_s06_audit_writer',
  'audit.workspace_owned(text,text)','EXECUTE') THEN
  RAISE EXCEPTION 'IAM 008 predecessor envelope unavailable' USING ERRCODE='42501';
 END IF;
END $predecessor$;

-- SRC-003/004: exact data-free constraint predicates, not schema-wide grants.
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION organization.valid_timezone(text)
 TO eaag_s02_owner,eaag_s041_identity_cap,eaag_s03_identity;
-- H08-010-SRC-005/006: exact data-free session projections for the restricted
-- root's transitive dependencies. The root-owned SECURITY DEFINER participants
-- identity.iam_p01_receipt/iam_p01_record_receipt call context_session, and
-- governance.iam_p01_execute/emit_audit plus identity.iam_p01_directory/read
-- call iam_p01_authenticate, as eaag_s02_owner. No runtime login gains access,
-- no table grant is added, and the owning readers keep their exact ACLs.
GRANT EXECUTE ON FUNCTION identity.context_session(text),
 identity.iam_p01_authenticate(text) TO eaag_s02_owner;

-- A write conflict, not SSI alone, makes stale SERIALIZABLE snapshots fail.
-- Never grant writer/runtime raw access to the fence or integrity-block table.
CREATE TABLE audit.iam_p01_integrity_fences (
 organization_id varchar(128) PRIMARY KEY
  CHECK(organization_id ~ '^[a-z][a-z0-9._-]{0,127}$'),
 generation bigint NOT NULL CHECK(generation>0)
);
ALTER TABLE audit.iam_p01_integrity_fences OWNER TO eaag_s06_audit_delivery;
ALTER TABLE audit.iam_p01_integrity_fences ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit.iam_p01_integrity_fences FORCE ROW LEVEL SECURITY;
REVOKE ALL ON audit.iam_p01_integrity_fences FROM PUBLIC;
CREATE POLICY iam_p01_fence_scope ON audit.iam_p01_integrity_fences
 TO eaag_s06_audit_delivery
 USING(organization_id=nullif(current_setting('eaag.organization_id',true),''))
 WITH CHECK(organization_id=nullif(current_setting('eaag.organization_id',true),''));
-- Existing blocks stay blocked. Seed under the verified installer identity.
INSERT INTO audit.iam_p01_integrity_fences(organization_id,generation)
 SELECT organization_id,1 FROM audit.integrity_blocks;

GRANT CREATE ON SCHEMA audit TO eaag_s06_audit_delivery;
CREATE FUNCTION audit.iam_p01_touch_integrity_fence(p_org text)
 RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF current_user<>'eaag_s06_audit_delivery'
 OR current_setting('transaction_isolation') NOT IN ('read committed','serializable')
 OR p_org IS NULL OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org THEN
  RAISE EXCEPTION 'IAM integrity fence scope denied' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_org,6061));
 INSERT INTO audit.iam_p01_integrity_fences AS f(organization_id,generation)
 VALUES(p_org,1) ON CONFLICT(organization_id)
 DO UPDATE SET generation=f.generation+1;
END $$;
ALTER FUNCTION audit.iam_p01_touch_integrity_fence(text) OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.iam_p01_touch_integrity_fence(text) FROM PUBLIC;

CREATE FUNCTION audit.iam_p01_integrity_block_fence() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE org text;
BEGIN
 IF TG_RELID<>'audit.integrity_blocks'::regclass
 OR TG_OP NOT IN ('INSERT','UPDATE','DELETE') THEN
  RAISE EXCEPTION 'IAM integrity fence trigger denied' USING ERRCODE='42501';
 END IF;
 IF TG_OP='UPDATE' AND NEW.organization_id IS DISTINCT FROM OLD.organization_id THEN
  RAISE EXCEPTION 'immutable integrity partition' USING ERRCODE='23514';
 END IF;
 IF TG_OP='DELETE' THEN org:=OLD.organization_id; ELSE org:=NEW.organization_id; END IF;
 PERFORM audit.iam_p01_touch_integrity_fence(org);
 IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END $$;
ALTER FUNCTION audit.iam_p01_integrity_block_fence() OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.iam_p01_integrity_block_fence() FROM PUBLIC;
CREATE TRIGGER iam_p01_integrity_block_fence
 BEFORE INSERT OR UPDATE OR DELETE ON audit.integrity_blocks
 FOR EACH ROW EXECUTE FUNCTION audit.iam_p01_integrity_block_fence();

CREATE FUNCTION audit.iam_p01_integrity_status_serializable(p_org text)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF current_user<>'eaag_s06_audit_delivery'
 OR session_user NOT IN ('eaag_fp005_management','eaag_fp005_operator')
 OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'IAM serializable integrity capability denied' USING ERRCODE='42501';
 END IF;
 PERFORM audit.iam_p01_touch_integrity_fence(p_org);
 -- An unseen committed fence insertion/update forces 40001 before this read.
 IF EXISTS(SELECT 1 FROM audit.integrity_blocks WHERE organization_id=p_org) THEN
  RETURN 'blocked';
 END IF;
 RETURN 'clear';
END $$;
ALTER FUNCTION audit.iam_p01_integrity_status_serializable(text) OWNER TO eaag_s06_audit_delivery;
REVOKE ALL ON FUNCTION audit.iam_p01_integrity_status_serializable(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.iam_p01_integrity_status_serializable(text)
 TO eaag_s06_audit_writer;
REVOKE CREATE ON SCHEMA audit FROM eaag_s06_audit_delivery;

-- SRC-001/002: preserve the entire closed append contract except two dependencies.
CREATE OR REPLACE FUNCTION audit.iam_p01_append_scoped(
 p_id text,p_type text,p_occurred timestamptz,p_actor text,p_action text,
 p_org text,p_ws text,p_resource text,p_kind text,p_request text,p_digest text,p_previous text)
 RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE old audit.events%ROWTYPE; head text; seq bigint; expected text; expected_kind text;
BEGIN
 IF current_user<>'eaag_s06_audit_writer'
 OR session_user NOT IN ('eaag_fp005_management','eaag_fp005_operator')
 OR current_setting('transaction_isolation')<>'serializable'
 OR p_org IS NULL OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org
 OR p_actor IS NULL OR p_actor !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR p_id IS NULL OR p_id !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR p_request IS NULL OR p_request !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR p_resource IS NULL OR p_resource !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR p_occurred IS NULL OR NOT isfinite(p_occurred)
 OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
 OR (p_previous IS NOT NULL AND p_previous !~ '^[0-9a-f]{64}$') THEN
  RAISE EXCEPTION 'IAM scoped Audit boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_ws IS NOT NULL AND NOT audit.workspace_owned(p_org,p_ws) THEN
  RAISE EXCEPTION 'IAM Audit workspace ownership mismatch' USING ERRCODE='42501';
 END IF;
 IF p_action IN ('organization.identity.list','organization.identity.read',
   'organization.identity.activity.read','membership.read','membership.scopes.read','identity.operation.read') THEN
  expected:='resource-read';
 ELSIF p_action IN ('membership.add','membership.suspend','membership.reactivate','membership.revoke') THEN
  expected:='membership-change';
 ELSIF p_action='identity.management.enroll' THEN expected:='role-assignment';
 ELSIF p_action='identity.subject.admit' THEN expected:='principal-change';
 ELSE RAISE EXCEPTION 'IAM scoped Audit action denied' USING ERRCODE='42501';
 END IF;
 expected_kind:=CASE WHEN p_action='organization.identity.list' THEN 'directory'
  WHEN p_action='identity.operation.read' THEN 'operation' ELSE 'principal' END;
 IF p_type IS DISTINCT FROM expected OR p_kind IS DISTINCT FROM expected_kind
 OR (p_ws IS NOT NULL AND p_action LIKE 'organization.identity.%') THEN
  RAISE EXCEPTION 'IAM scoped Audit type mismatch' USING ERRCODE='23514';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_org,6061));
 IF audit.iam_p01_integrity_status_serializable(p_org) IS DISTINCT FROM 'clear' THEN
  RAISE EXCEPTION 'IAM Audit partition blocked' USING ERRCODE='42501';
 END IF;
 SELECT * INTO old FROM audit.events WHERE audit_event_id=p_id;
 IF FOUND THEN
  IF ROW(old.schema_version,old.event_type,old.occurred_at,old.principal_id,old.principal_type,
    old.scope_type,old.organization_id,old.workspace_id,old.action,old.outcome,old.reason_code,
    old.request_id,old.correlation_id,old.resource_id,old.resource_kind,old.resource_revision,old.integrity_digest)
   IS DISTINCT FROM ROW('v1alpha1',p_type,p_occurred,p_actor,'human-user',
    CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END,p_org,p_ws,
    p_action,'succeeded','iam-p01',p_request,p_request,p_resource,p_kind,NULL,p_digest) THEN
   RAISE EXCEPTION 'conflicting IAM scoped Audit identity' USING ERRCODE='23505';
  END IF;
  RETURN QUERY SELECT old.sequence,old.previous_digest::text; RETURN;
 END IF;
 IF (SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id)
  WHERE e.organization_id=p_org AND o.delivery_state<>'acked')>=1024 THEN
  RAISE EXCEPTION 'IAM Audit queue capacity exhausted' USING ERRCODE='53000';
 END IF;
 SELECT integrity_digest INTO head FROM audit.events WHERE organization_id=p_org ORDER BY sequence DESC LIMIT 1;
 IF p_previous IS DISTINCT FROM head THEN
  RAISE EXCEPTION 'stale scoped Audit head' USING ERRCODE='40001';
 END IF;
 INSERT INTO audit.events(audit_event_id,schema_version,event_type,occurred_at,
  principal_id,principal_type,scope_type,organization_id,workspace_id,action,outcome,reason_code,
  request_id,correlation_id,classification,changed_field_names,actor_resolution,
  resource_id,resource_kind,previous_digest,integrity_digest)
 VALUES(p_id,'v1alpha1',p_type,p_occurred,p_actor,'human-user',
  CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END,p_org,p_ws,p_action,'succeeded','iam-p01',
  p_request,p_request,'internal','[]'::jsonb,'authenticated',p_resource,p_kind,p_previous,p_digest)
 RETURNING sequence INTO seq;
 INSERT INTO audit.outbox(audit_event_id) VALUES(p_id);
 RETURN QUERY SELECT seq,p_previous;
END $$;
ALTER FUNCTION audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)
 OWNER TO eaag_s06_audit_writer;
-- CREATE OR REPLACE preserves the previous exact private ACL; no new runtime EXECUTE.
DO $postconditions$
BEGIN
 IF NOT has_function_privilege('eaag_s02_owner','organization.valid_identifier(text)','EXECUTE')
 OR EXISTS(SELECT 1 FROM pg_roles WHERE rolname IN
  ('eaag_s02_owner','eaag_s041_identity_cap','eaag_s03_identity')
  AND NOT has_function_privilege(oid,'organization.valid_timezone(text)'::regprocedure,'EXECUTE'))
 OR NOT has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')
 OR NOT has_function_privilege('eaag_s02_owner','identity.iam_p01_authenticate(text)','EXECUTE')
 OR has_table_privilege('eaag_s06_audit_writer','organization.workspaces','SELECT')
 OR has_table_privilege('eaag_s06_audit_writer','audit.iam_p01_integrity_fences','SELECT')
 OR has_schema_privilege('eaag_s06_audit_delivery','audit','CREATE')
 OR EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL
  aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.oid IN ('audit.iam_p01_touch_integrity_fence(text)'::regprocedure,
   'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,
   'audit.iam_p01_integrity_block_fence()'::regprocedure)
  AND a.grantee=0 AND a.privilege_type='EXECUTE') THEN
  RAISE EXCEPTION 'IAM 008 postcondition unavailable' USING ERRCODE='42501';
 END IF;
END $postconditions$;
