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
-- H08/016 exact implicit-trigger dependency: identity.managed_disable_guard()
-- is SECURITY INVOKER and evaluates governance.subject_is_managed() while the
-- restricted root updates identity.principals. Plan evaluation may evaluate the
-- function call even when status is unchanged, so the invoking owner requires
-- EXECUTE on that data-free projection. Grant only that exact dependency; no
-- table grant, no PUBLIC grant, no runtime login grant and no guard removal.
GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner;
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

-- H08/015 narrow successor correction: confirmed PL/pgSQL precedence defect in
-- acc01_006 governance.iam_p01_execute. Parentheses force the JSONB key
-- whitelist to compute (preferences) - ARRAY[...] before the preceding ->.

CREATE OR REPLACE FUNCTION governance.iam_p01_execute(
 p_digest text,p_command jsonb,p_receipt jsonb,p_audit jsonb,p_verifier text)
  RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog
  SET eaag.organization_id='' AS $$
 DECLARE actor text; action text; scope jsonb; expected_scope jsonb; scope_kind text;
   org text; ws text; target text; expected bigint; credential_value text; requested_display_name text;
  locale_value text; timezone_value text; existing_receipt jsonb; current_status text;
  current_version bigint; new_version bigint; permission_name text; transition_to text;
  current_org record; session_row record; org_row record;
 BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_digest IS NULL OR p_audit IS NULL THEN
  RAISE EXCEPTION 'IAM execution boundary denied' USING ERRCODE='42501';
 END IF;
 SELECT actor_id INTO actor FROM identity.iam_p01_authenticate(p_digest);
 IF actor IS NULL THEN RAISE EXCEPTION 'IAM authentication required' USING ERRCODE='42501'; END IF;
 IF p_command IS NULL THEN
  IF p_receipt IS NOT NULL THEN RAISE EXCEPTION 'unexpected IAM receipt' USING ERRCODE='23514'; END IF;
  PERFORM governance.iam_p01_emit_audit(p_digest,p_audit);
  RETURN true;
 END IF;
 IF jsonb_typeof(p_command)<>'object'
  OR p_command - ARRAY['operationId','action','scope','principalId','expectedVersion','displayName','sessionId','preferences'] <> '{}'::jsonb
  OR p_command->>'operationId' IS NULL OR p_command->>'operationId' !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_command->>'action' IS NULL
  OR p_command->>'principalId' IS NULL OR p_command->>'principalId' !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_receipt IS NULL OR jsonb_typeof(p_receipt)<>'object'
  OR p_receipt - ARRAY['operationId','action','scope','principalId','version','outcome','fingerprint'] <> '{}'::jsonb
  OR p_receipt->>'operationId' IS DISTINCT FROM p_command->>'operationId'
  OR p_receipt->>'action' IS DISTINCT FROM p_command->>'action'
  OR p_receipt->>'principalId' IS DISTINCT FROM p_command->>'principalId'
  OR p_receipt->'scope' IS DISTINCT FROM p_command->'scope'
  OR p_receipt->>'outcome' IS DISTINCT FROM 'committed'
  OR p_receipt->>'fingerprint' IS NULL OR p_receipt->>'fingerprint' !~ '^[0-9a-f]{64}$'
  OR (p_receipt->>'version') !~ '^[0-9]{1,18}$' OR (p_receipt->>'version')::bigint<1
  OR p_audit->>'action' IS DISTINCT FROM p_command->>'action'
  OR p_audit->>'outcome' IS DISTINCT FROM 'succeeded'
  OR p_audit->'scope' IS DISTINCT FROM p_command->'scope'
  OR p_audit->>'resource' IS DISTINCT FROM p_command->>'principalId'
  OR p_audit->>'principal' IS DISTINCT FROM actor
  OR p_audit->>'kind' IS DISTINCT FROM 'principal' THEN
  RAISE EXCEPTION 'invalid IAM command/receipt/Audit binding' USING ERRCODE='23514';
 END IF;
 action:=p_command->>'action'; scope:=p_command->'scope';
 IF action NOT IN ('identity.create','identity.update','identity.suspend','identity.reactivate',
  'identity.sessions.revoke','membership.add','membership.suspend','membership.reactivate','membership.revoke')
  OR jsonb_typeof(scope)<>'object' OR scope->>'type' NOT IN ('platform','organization','workspace') THEN
  RAISE EXCEPTION 'unsupported IAM operation' USING ERRCODE='23514';
 END IF;
 scope_kind:=scope->>'type'; org:=scope->>'organizationId'; ws:=scope->>'workspaceId';
 IF scope_kind='platform' AND org IS NULL AND ws IS NULL THEN
  expected_scope:=jsonb_build_object('type','platform');
 ELSIF scope_kind='organization' AND org IS NOT NULL AND ws IS NULL
  AND org ~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  expected_scope:=jsonb_build_object('type','organization','organizationId',org);
 ELSIF scope_kind='workspace' AND org IS NOT NULL AND ws IS NOT NULL
  AND org ~ '^[a-z][a-z0-9._-]{0,127}$' AND ws ~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  expected_scope:=jsonb_build_object('type','workspace','organizationId',org,'workspaceId',ws);
 ELSE RAISE EXCEPTION 'invalid IAM scope contract' USING ERRCODE='23514'; END IF;
 IF scope IS DISTINCT FROM expected_scope THEN RAISE EXCEPTION 'invalid IAM scope' USING ERRCODE='23514'; END IF;
 target:=p_command->>'principalId';
 IF action LIKE 'identity.%' AND scope_kind<>'platform'
  OR action LIKE 'membership.%' AND scope_kind='platform' THEN
  RAISE EXCEPTION 'IAM action scope mismatch' USING ERRCODE='23514';
 END IF;
 IF action IN ('identity.create','membership.add') AND p_command ? 'expectedVersion' THEN
  RAISE EXCEPTION 'creation does not accept expected revision' USING ERRCODE='23514';
 END IF;
 IF action IN ('identity.update','identity.suspend','identity.reactivate','identity.sessions.revoke',
  'membership.suspend','membership.reactivate','membership.revoke') THEN
  IF (p_command->>'expectedVersion') IS NULL OR (p_command->>'expectedVersion') !~ '^[0-9]{1,18}$'
   OR (p_command->>'expectedVersion')::bigint<1 THEN
   RAISE EXCEPTION 'expected IAM revision required' USING ERRCODE='23514';
  END IF;
  expected:=(p_command->>'expectedVersion')::bigint;
 ELSE expected:=NULL; END IF;
 IF action IN ('identity.create','identity.update') THEN
   requested_display_name:=p_command->>'displayName';
   IF requested_display_name IS NULL OR length(requested_display_name) NOT BETWEEN 1 AND 512 THEN
   RAISE EXCEPTION 'supported IAM display name required' USING ERRCODE='23514';
  END IF;
  IF p_command ? 'preferences' THEN
   IF jsonb_typeof(p_command->'preferences')<>'object'
    OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb
    OR p_command->'preferences'->>'locale' NOT IN ('en','fa')
    OR NOT organization.valid_timezone(p_command->'preferences'->>'timezone') THEN
    RAISE EXCEPTION 'invalid IAM regional preferences' USING ERRCODE='23514';
   END IF;
   locale_value:=p_command->'preferences'->>'locale';
   timezone_value:=p_command->'preferences'->>'timezone';
  ELSE locale_value:='en'; timezone_value:='UTC'; END IF;
 ELSE
  IF p_command ? 'displayName' OR p_command ? 'preferences' THEN
   RAISE EXCEPTION 'unexpected IAM profile fields' USING ERRCODE='23514';
  END IF;
 END IF;
 IF action='identity.create' THEN
   credential_value:=p_verifier;
   IF credential_value IS NULL OR length(credential_value)>512 OR left(credential_value,10)<>'$argon2id$' OR p_command ? 'sessionId' THEN
   RAISE EXCEPTION 'invalid local credential provisioning' USING ERRCODE='23514';
  END IF;
 ELSE
  IF p_verifier IS NOT NULL THEN RAISE EXCEPTION 'unexpected IAM credential field' USING ERRCODE='23514'; END IF;
 END IF;
 IF action='identity.sessions.revoke' THEN
  IF p_command->>'sessionId' IS NULL OR p_command->>'sessionId' !~ '^[a-z][a-z0-9._-]{0,127}$'
   OR p_command ? 'displayName' OR p_command ? 'preferences' THEN
   RAISE EXCEPTION 'invalid session revocation' USING ERRCODE='23514';
  END IF;
 ELSIF p_command ? 'sessionId' THEN RAISE EXCEPTION 'unexpected IAM session field' USING ERRCODE='23514'; END IF;
 -- Permission check is authoritative current-session input; Python Policy has
 -- already evaluated it as well. Neither side replaces the other.
 IF scope_kind='platform' THEN
  permission_name:=CASE action WHEN 'identity.update' THEN 'identity.update'
   WHEN 'identity.suspend' THEN 'identity.suspend' WHEN 'identity.reactivate' THEN 'identity.reactivate'
   WHEN 'identity.sessions.revoke' THEN 'identity.sessions.revoke' ELSE 'identity.create' END;
  PERFORM governance.iam_p01_require(p_digest,NULL,NULL,permission_name);
 ELSE
  IF action LIKE 'membership.%' THEN
   IF org IS NULL THEN RAISE EXCEPTION 'organization scope required' USING ERRCODE='23514'; END IF;
   IF scope_kind='organization' THEN
    PERFORM governance.iam_p01_require(p_digest,org,NULL,'membership.manage');
    permission_name:='membership.manage';
   ELSE
    PERFORM governance.iam_p01_require(p_digest,org,ws,'workspace.membership.manage');
    permission_name:='workspace.membership.manage';
    IF action='membership.add' THEN
     PERFORM governance.iam_p01_require(p_digest,org,NULL,'membership.manage');
    END IF;
   END IF;
  ELSE RAISE EXCEPTION 'IAM action scope mismatch' USING ERRCODE='23514'; END IF;
 END IF;
  PERFORM set_config('eaag.organization_id',coalesce(org,''),true);
  SELECT r.receipt INTO existing_receipt FROM identity.iam_operation_receipts r
  WHERE r.actor_id=actor AND r.operation_id=p_command->>'operationId' FOR UPDATE;
 IF FOUND THEN RAISE EXCEPTION 'IAM operation key already used' USING ERRCODE='23505'; END IF;
 IF action='identity.create' THEN
  IF EXISTS(SELECT 1 FROM identity.principals WHERE principal_id=target) THEN
   RAISE EXCEPTION 'IAM identity already exists' USING ERRCODE='23505';
  END IF;
  INSERT INTO identity.principals(principal_id,principal_type,display_name,status,version,locale,business_timezone)
   VALUES(target,'human-user',requested_display_name,'active',1,locale_value,timezone_value);
  INSERT INTO identity.credentials(principal_id,verifier,version,revoked)
   VALUES(target,credential_value,1,false);
  new_version:=1;
 ELSIF action='identity.update' THEN
  SELECT status,version INTO current_status,current_version FROM identity.principals
   WHERE principal_id=target AND principal_type='human-user' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'IAM identity unavailable' USING ERRCODE='42501'; END IF;
  IF current_version<>expected THEN RAISE EXCEPTION 'IAM revision conflict' USING ERRCODE='40001'; END IF;
   IF EXISTS(SELECT 1 FROM identity.principals p WHERE p.principal_id=target
    AND p.display_name=requested_display_name
    AND p.locale=locale_value AND p.business_timezone=timezone_value) THEN
   RAISE EXCEPTION 'IAM profile unchanged' USING ERRCODE='23514';
  END IF;
   UPDATE identity.principals p SET display_name=requested_display_name,locale=locale_value,
    business_timezone=timezone_value,version=p.version+1 WHERE p.principal_id=target AND p.version=expected;
  new_version:=expected+1;
 ELSIF action IN ('identity.suspend','identity.reactivate') THEN
  IF action IN ('identity.suspend') AND actor=target THEN
   RAISE EXCEPTION 'IAM self lockout denied' USING ERRCODE='42501';
  END IF;
  PERFORM identity.iam_p01_lifecycle(p_digest,target,action,expected);
  new_version:=expected+1;
   FOR org_row IN SELECT organization_id FROM
    organization.iam_p01_subject_organizations(p_digest,target,action) LOOP
   PERFORM governance.iam_p01_assert_coverage(org_row.organization_id);
  END LOOP;
 ELSIF action='identity.sessions.revoke' THEN
  SELECT s.principal_id,s.session_id,s.revoked INTO session_row FROM identity.sessions s
   WHERE s.principal_id=target AND s.session_id=p_command->>'sessionId' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'IAM session unavailable' USING ERRCODE='42501'; END IF;
  IF session_row.revoked AND expected=2 THEN new_version:=2;
  ELSIF NOT session_row.revoked AND expected=1 THEN
   UPDATE identity.sessions SET revoked=true WHERE principal_id=target AND session_id=session_row.session_id;
   new_version:=2;
  ELSE RAISE EXCEPTION 'IAM session revision conflict' USING ERRCODE='40001'; END IF;
 ELSIF action='membership.add' THEN
  SELECT principal_id,status INTO current_org FROM identity.principals
   WHERE principal_id=target AND principal_type='human-user' FOR UPDATE;
  IF NOT FOUND OR current_org.status<>'active' THEN
   RAISE EXCEPTION 'eligible IAM subject unavailable' USING ERRCODE='42501';
  END IF;
  IF scope_kind='organization' THEN
    IF NOT organization.iam_p01_organization_active(org) THEN
    RAISE EXCEPTION 'organization unavailable' USING ERRCODE='42501';
   END IF;
   IF EXISTS(SELECT 1 FROM organization.organization_memberships WHERE organization_id=org AND principal_id=target) THEN
    RAISE EXCEPTION 'IAM membership already exists' USING ERRCODE='23505';
   END IF;
   UPDATE governance.iam_p01_admissions SET consumed=true WHERE actor_id=actor AND organization_id=org
    AND subject_id=target AND consumed=false AND operator_id<>actor;
   IF NOT FOUND THEN RAISE EXCEPTION 'approved IAM subject admission required' USING ERRCODE='42501'; END IF;
   INSERT INTO organization.organization_memberships(organization_id,principal_id,status,version)
   VALUES(org,target,'active',1);
   new_version:=1;
  ELSE
   IF NOT organization.iam_p01_workspace_effective(org,ws) THEN
    RAISE EXCEPTION 'workspace unavailable' USING ERRCODE='42501';
   END IF;
   IF NOT EXISTS(SELECT 1 FROM organization.organization_memberships WHERE organization_id=org
    AND principal_id=target AND status='active') THEN
    RAISE EXCEPTION 'active organization membership required' USING ERRCODE='42501';
   END IF;
   IF EXISTS(SELECT 1 FROM organization.workspace_memberships WHERE organization_id=org
    AND workspace_id=ws AND principal_id=target) THEN
    RAISE EXCEPTION 'IAM workspace membership already exists' USING ERRCODE='23505';
   END IF;
   INSERT INTO organization.workspace_memberships(organization_id,workspace_id,principal_id,status,version)
   VALUES(org,ws,target,'active',1);
   new_version:=1;
  END IF;
 ELSE
  IF action IN ('membership.suspend','membership.revoke') AND actor=target THEN
   RAISE EXCEPTION 'IAM self lockout denied' USING ERRCODE='42501';
  END IF;
  IF scope_kind='organization' THEN
   SELECT status,version INTO current_status,current_version FROM organization.organization_memberships
    WHERE organization_id=org AND principal_id=target FOR UPDATE;
  ELSE
   SELECT status,version INTO current_status,current_version FROM organization.workspace_memberships
    WHERE organization_id=org AND workspace_id=ws AND principal_id=target FOR UPDATE;
  END IF;
  IF NOT FOUND THEN RAISE EXCEPTION 'IAM membership unavailable' USING ERRCODE='42501'; END IF;
  IF current_version<>expected THEN RAISE EXCEPTION 'IAM revision conflict' USING ERRCODE='40001'; END IF;
  IF action='membership.suspend' AND current_status='active' THEN transition_to:='suspended';
  ELSIF action='membership.reactivate' AND current_status='suspended' THEN transition_to:='active';
  ELSIF action='membership.revoke' AND current_status IN ('active','suspended') THEN transition_to:='revoked';
  ELSE RAISE EXCEPTION 'invalid IAM membership transition' USING ERRCODE='23514'; END IF;
  IF scope_kind='organization' THEN
   UPDATE organization.organization_memberships SET status=transition_to,version=version+1
    WHERE organization_id=org AND principal_id=target AND version=expected;
  ELSE
   UPDATE organization.workspace_memberships SET status=transition_to,version=version+1
    WHERE organization_id=org AND workspace_id=ws AND principal_id=target AND version=expected;
  END IF;
  IF NOT FOUND THEN RAISE EXCEPTION 'IAM revision conflict' USING ERRCODE='40001'; END IF;
  new_version:=expected+1;
  IF scope_kind='organization' AND action IN ('membership.suspend','membership.revoke') THEN
   PERFORM governance.iam_p01_assert_coverage(org);
  END IF;
 END IF;
 IF (p_receipt->>'version')::bigint<>new_version THEN
  RAISE EXCEPTION 'IAM receipt revision mismatch' USING ERRCODE='23514';
 END IF;
 PERFORM identity.iam_p01_record_receipt(p_digest,p_receipt,permission_name);
 PERFORM governance.iam_p01_emit_audit(p_digest,p_audit);
 RETURN true;
 END $$;
ALTER FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)
 OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)
 TO eaag_fp005_management,eaag_s02_owner;
DO $postconditions$
BEGIN
 IF NOT has_function_privilege('eaag_s02_owner','organization.valid_identifier(text)','EXECUTE')
 OR EXISTS(SELECT 1 FROM pg_roles WHERE rolname IN
  ('eaag_s02_owner','eaag_s041_identity_cap','eaag_s03_identity')
  AND NOT has_function_privilege(oid,'organization.valid_timezone(text)'::regprocedure,'EXECUTE'))
 OR NOT has_function_privilege('eaag_s02_owner','identity.context_session(text)','EXECUTE')
 OR NOT has_function_privilege('eaag_s02_owner','identity.iam_p01_authenticate(text)','EXECUTE')
 OR NOT has_function_privilege('eaag_s02_owner','governance.subject_is_managed(text)','EXECUTE')
 OR EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL
  aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.oid='governance.subject_is_managed(text)'::regprocedure
   AND a.grantee=0 AND a.privilege_type='EXECUTE')
 OR has_table_privilege('eaag_s06_audit_writer','organization.workspaces','SELECT')
 OR has_table_privilege('eaag_s06_audit_writer','audit.iam_p01_integrity_fences','SELECT')
 OR has_schema_privilege('eaag_s06_audit_delivery','audit','CREATE')
 OR EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL
  aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE p.oid IN ('audit.iam_p01_touch_integrity_fence(text)'::regprocedure,
   'audit.iam_p01_integrity_status_serializable(text)'::regprocedure,
   'audit.iam_p01_integrity_block_fence()'::regprocedure)
  AND a.grantee=0 AND a.privilege_type='EXECUTE')
 OR NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.oid='governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)'::regprocedure
  AND r.rolname='eaag_s02_owner' AND p.prosecdef
  AND p.proconfig @> ARRAY['search_path=pg_catalog']
  AND position('(p_command->''preferences'') - ARRAY' in p.prosrc)>0
  AND position('OR p_command->''preferences'' - ARRAY' in p.prosrc)=0) THEN
  RAISE EXCEPTION 'IAM 008 postcondition unavailable' USING ERRCODE='42501';
 END IF;
END $postconditions$;
