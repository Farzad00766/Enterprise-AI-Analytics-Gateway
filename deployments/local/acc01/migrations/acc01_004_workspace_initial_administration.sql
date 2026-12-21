-- ACC-01-ORG-H01. Additive workspace creation journey completion after acc01_003.
-- Historical accepted migrations and the acc01_003 migration body are preserved.
-- Adds only bounded initial Workspace administrator provisioning to an authorized
-- workspace.create operation. No general membership/role administration, implicit
-- inheritance, runtime table grant, role membership or PUBLIC execution is added.

DO $$
DECLARE ledger text;
BEGIN
 IF to_regclass('organization.workspaces') IS NULL
  OR to_regclass('governance.assignments') IS NULL
  OR to_regclass('s02_migrations.alembic_version') IS NULL THEN
  RAISE EXCEPTION 'workspace initial administration predecessor unavailable' USING ERRCODE='23514';
 END IF;
 SELECT version_num INTO ledger FROM s02_migrations.alembic_version;
 IF ledger IS DISTINCT FROM 'acc01_003' THEN
  RAISE EXCEPTION 'workspace initial administration predecessor revision mismatch' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM information_schema.columns
  WHERE table_schema='organization' AND table_name='workspaces'
   AND column_name='parent_workspace_id')
  OR NOT EXISTS(SELECT 1 FROM information_schema.columns
   WHERE table_schema='governance' AND table_name='assignments'
    AND column_name='inheritance_scope')
  OR to_regprocedure('organization.acc01_active_organization_member(text,text)') IS NOT NULL
  OR to_regprocedure('governance.acc01_execute_workspace_create_initial_admin('
   'text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,'
   'text,text,text,timestamptz,text,text,text,text,text)') IS NOT NULL THEN
  RAISE EXCEPTION 'workspace initial administration object already exists or predecessor incomplete'
   USING ERRCODE='23514';
 END IF;
END $$;

-- 1. Extend the existing canonical management Audit action allowlist --------------
-- The historical fp005_005 migration body remains untouched; this additive
-- replacement only adds the new closed workspace initial-administration action.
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
  'workspace.create','workspace.initial-administration','workspace.update',
  'workspace.settings.update','workspace.suspend','workspace.reactivate','identity.http.denial')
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

-- 2. Bounded active-organization-membership projection for initial admin eligibility -
CREATE FUNCTION organization.acc01_active_organization_member(
 p_org text,p_principal text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p_org IS NOT NULL AND p_principal IS NOT NULL
  AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
  AND p_principal ~ '^[a-z][a-z0-9._-]{0,127}$'
  AND EXISTS(SELECT 1 FROM organization.organization_memberships m
   JOIN organization.organizations o ON o.organization_id=m.organization_id
   WHERE m.organization_id=p_org AND m.principal_id=p_principal
    AND m.status='active' AND o.status='active')
 $$;
ALTER FUNCTION organization.acc01_active_organization_member(text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_active_organization_member(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_active_organization_member(text,text)
 TO eaag_s03_identity;

-- 3. Atomic workspace + initial workspace administrator + mandatory Audit ------------
CREATE FUNCTION governance.acc01_execute_workspace_create_initial_admin(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_workspace_id text,p_parent_workspace_id text,p_name text,p_timezone text,
 p_policy_refs text,p_administrator_id text,p_role_id text,p_assignment_id text,
 p_now timestamptz,p_request_id text,p_event_id text,p_event_digest text,
 p_event_admin_id text,p_event_admin_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text; refs jsonb; parent_active boolean;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operation<>'workspace.create' OR p_org IS NULL OR p_ws IS NOT NULL
  OR p_workspace_id IS NULL OR p_workspace_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR (p_parent_workspace_id IS NOT NULL
   AND p_parent_workspace_id !~ '^[a-z][a-z0-9._-]{0,127}$')
  OR p_parent_workspace_id=p_workspace_id
  OR p_administrator_id IS NULL
  OR p_administrator_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_role_id IS NULL OR p_role_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_assignment_id IS NULL OR p_assignment_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_administrator_id<>p_subject OR p_role_id=p_assignment_id
  OR p_name IS NULL OR length(p_name) NOT BETWEEN 1 AND 512
  OR p_policy_refs IS NULL OR p_now IS NULL OR NOT isfinite(p_now)
  OR p_event_id IS NULL OR p_event_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_event_admin_id IS NULL OR p_event_admin_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_event_id=p_event_admin_id THEN
  RAISE EXCEPTION 'workspace create initial administration denied' USING ERRCODE='42501';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'workspace.execution',p_operation,p_org,p_policy,p_workspace_id,p_parent_workspace_id,
  p_name,p_timezone,p_policy_refs,p_administrator_id,p_role_id,p_assignment_id,
  p_request_id,p_event_id,p_event_admin_id]);
 SELECT b.correlation_ref INTO correlation
  FROM governance.fp005_begin_management_execution(
   p_approval,p_intent,p_session,p_actor,p_actor_type,p_subject,p_operation,
   p_org,p_ws,p_policy,computed) b;
 refs:=p_policy_refs::jsonb;
 IF NOT organization.valid_policy_refs(refs)
  OR (p_timezone IS NOT NULL AND NOT organization.valid_timezone(p_timezone)) THEN
  RAISE EXCEPTION 'invalid workspace settings payload' USING ERRCODE='23514';
 END IF;
 PERFORM set_config('eaag.organization_id',p_org,true);
 IF NOT EXISTS(SELECT 1 FROM organization.organizations o
  WHERE o.organization_id=p_org AND o.status='active') THEN
  RAISE EXCEPTION 'active owning organization required' USING ERRCODE='40001';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM organization.organization_memberships m
  WHERE m.organization_id=p_org AND m.principal_id=p_administrator_id
   AND m.status='active') THEN
  RAISE EXCEPTION 'initial workspace administrator unavailable' USING ERRCODE='42501';
 END IF;
 IF p_parent_workspace_id IS NOT NULL THEN
  IF NOT EXISTS(SELECT 1 FROM organization.workspaces p
   WHERE p.organization_id=p_org AND p.workspace_id=p_parent_workspace_id) THEN
   RAISE EXCEPTION 'parent workspace unavailable' USING ERRCODE='23514';
  END IF;
  WITH RECURSIVE chain(workspace_id,parent_workspace_id,status,depth,path) AS (
   SELECT p.workspace_id,p.parent_workspace_id,p.status,1,ARRAY[p.workspace_id]::varchar[]
   FROM organization.workspaces p
   WHERE p.organization_id=p_org AND p.workspace_id=p_parent_workspace_id
   UNION ALL
   SELECT p.workspace_id,p.parent_workspace_id,p.status,c.depth+1,c.path||p.workspace_id
   FROM chain c JOIN organization.workspaces p
    ON p.organization_id=p_org AND p.workspace_id=c.parent_workspace_id
   WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
  )
  SELECT (count(*) BETWEEN 1 AND 7
   AND coalesce(bool_or(parent_workspace_id IS NULL),false)
   AND coalesce(bool_and(status='active'),false))
  INTO parent_active FROM chain;
  IF parent_active IS NOT TRUE THEN
   RAISE EXCEPTION 'parent workspace is not effective active' USING ERRCODE='23514';
  END IF;
 END IF;
 INSERT INTO organization.workspaces(organization_id,workspace_id,parent_workspace_id,
  name,owner_id,owner_type,status,version,created_at,updated_at,business_timezone,policy_refs)
 VALUES(p_org,p_workspace_id,p_parent_workspace_id,p_name,p_actor,'human-user','active',1,
  p_now,p_now,p_timezone,refs);
 INSERT INTO organization.workspace_memberships(organization_id,workspace_id,principal_id,
  status,version)
 VALUES(p_org,p_workspace_id,p_administrator_id,'active',1);
 INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version)
 VALUES(p_org,p_role_id,'Initial workspace administrator','workspace',p_workspace_id,1);
 INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type) VALUES
  (p_org,p_role_id,'workspace.read','workspace'),
  (p_org,p_role_id,'workspace.update','workspace'),
  (p_org,p_role_id,'workspace.suspend','workspace'),
  (p_org,p_role_id,'workspace.reactivate','workspace');
 INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,
  role_id,scope_type,workspace_id,version,status,inheritance_scope)
 VALUES(p_org,p_assignment_id,p_administrator_id,'human-user',p_role_id,'workspace',
  p_workspace_id,1,'active','self');
 PERFORM governance.fp005_append_execution_audit(
  p_event_id,p_now,p_actor,'workspace.create',p_request_id,correlation,
  p_workspace_id,'workspace','v1',p_event_digest);
 PERFORM governance.fp005_append_execution_audit(
  p_event_admin_id,p_now,p_actor,'workspace.initial-administration',p_request_id,correlation,
  p_administrator_id,'principal',NULL,p_event_admin_digest);
 RETURN true;
END $$;
ALTER FUNCTION governance.acc01_execute_workspace_create_initial_admin(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,timestamptz,text,text,text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.acc01_execute_workspace_create_initial_admin(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,timestamptz,text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.acc01_execute_workspace_create_initial_admin(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,timestamptz,text,text,text,text,text) TO eaag_fp005_management;
