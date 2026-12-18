-- Forward completion after applied fp005_006. No historical migration is rewritten.
-- Adds the dedicated NOLOGIN execution owner, protected durable-intent binding,
-- authoritative issuance/verification, and bounded SECURITY DEFINER execution
-- entrypoints. Approval consumption, business mutation and canonical Audit occur
-- in one caller transaction; any failure rolls all three back. No runtime role
-- receives protected-table privileges, PUBLIC execution, role membership or
-- caller-controlled authorization.

-- 1. Repair bounded grants from fp005_006 --------------------------------------------
-- Approval owner needs schema visibility and the existing closed Identity/Governance
-- projections; runtime roles still receive no protected-table grants.
GRANT USAGE ON SCHEMA identity,governance,organization TO eaag_fp005_approval_owner;
GRANT EXECUTE ON FUNCTION identity.context_session(text) TO eaag_fp005_approval_owner;
GRANT EXECUTE ON FUNCTION identity.principal_eligibility(text)
 TO eaag_fp005_approval_owner;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text)
 TO eaag_fp005_approval_owner;
GRANT EXECUTE ON FUNCTION governance.context_roles(text,text,text)
 TO eaag_fp005_approval_owner;
GRANT SELECT ON governance.platform_roles,governance.initial_platform_assignments
 TO eaag_fp005_approval_owner;
-- Management profile verification must read the migration ledger (SELECT only).
GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management;
GRANT SELECT ON s02_migrations.alembic_version TO eaag_fp005_management;

-- The standalone approval paths are retired. Only the atomic execution boundary may
-- issue a bound approval or consume it together with the business mutation and Audit.
REVOKE EXECUTE ON FUNCTION governance.fp005_issue_management_approval(
 text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 FROM eaag_fp005_operator;
REVOKE EXECUTE ON FUNCTION governance.fp005_consume_management_approval(
 text,text,text,text,text,text,text) FROM eaag_fp005_management;

-- 2. Durable Intent and stronger approval binding ------------------------------------
ALTER TABLE governance.fp005_management_approvals
 ADD COLUMN intent_id varchar(128),
 ADD COLUMN payload_digest char(64),
 ADD COLUMN actor_session_digest char(64);
ALTER TABLE governance.fp005_management_approvals
 ADD CONSTRAINT fp005_approval_intent_shape CHECK (
  (intent_id IS NULL AND payload_digest IS NULL AND actor_session_digest IS NULL)
  OR (intent_id IS NOT NULL AND organization.valid_identifier(intent_id)
      AND payload_digest ~ '^[0-9a-f]{64}$'
      AND actor_session_digest ~ '^[0-9a-f]{64}$'));
CREATE UNIQUE INDEX fp005_approval_intent_unique
 ON governance.fp005_management_approvals(intent_id) WHERE intent_id IS NOT NULL;

CREATE TABLE governance.fp005_management_intents (
 intent_id varchar(128) PRIMARY KEY CHECK (organization.valid_identifier(intent_id)),
 approval_id varchar(128) NOT NULL UNIQUE CHECK (organization.valid_identifier(approval_id)),
 actor_id varchar(128) NOT NULL CHECK (organization.valid_identifier(actor_id)),
 actor_type varchar(32) NOT NULL CHECK (actor_type IN ('human-user','service-account')),
 operator_id varchar(128) NOT NULL CHECK (organization.valid_identifier(operator_id)),
 subject_id varchar(128) NOT NULL CHECK (organization.valid_identifier(subject_id)),
 operation varchar(128) NOT NULL,
 organization_id varchar(128)
  CHECK (organization_id IS NULL OR organization.valid_identifier(organization_id)),
 workspace_id varchar(128)
  CHECK (workspace_id IS NULL OR organization.valid_identifier(workspace_id)),
 policy_ref varchar(128) NOT NULL CHECK (organization.valid_identifier(policy_ref)),
 correlation_ref varchar(128) NOT NULL CHECK (organization.valid_identifier(correlation_ref)),
 payload_digest char(64) NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
 actor_session_digest char(64) NOT NULL CHECK (actor_session_digest ~ '^[0-9a-f]{64}$'),
 issued_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 consumed boolean NOT NULL DEFAULT false,
 consumed_at timestamptz,
 revoked boolean NOT NULL DEFAULT false,
 CHECK (isfinite(issued_at) AND isfinite(expires_at) AND expires_at > issued_at),
 CHECK (consumed = (consumed_at IS NOT NULL))
);
ALTER TABLE governance.fp005_management_intents OWNER TO eaag_fp005_approval_owner;
ALTER TABLE governance.fp005_management_intents ENABLE ROW LEVEL SECURITY;
ALTER TABLE governance.fp005_management_intents FORCE ROW LEVEL SECURITY;
CREATE POLICY fp005_intent_owner_access ON governance.fp005_management_intents
 TO eaag_fp005_approval_owner USING (true) WITH CHECK (true);
REVOKE ALL ON governance.fp005_management_intents FROM PUBLIC;
ALTER TABLE governance.fp005_management_approvals
 ADD CONSTRAINT fp005_approval_intent_fk
 FOREIGN KEY (intent_id) REFERENCES governance.fp005_management_intents(intent_id)
 DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE governance.fp005_management_intents
 ADD CONSTRAINT fp005_intent_approval_fk
 FOREIGN KEY (approval_id) REFERENCES governance.fp005_management_approvals(approval_id)
 DEFERRABLE INITIALLY DEFERRED;

-- 3. Authoritative actor/scope authority projection ---------------------------------
-- Lifecycle reactivation must validate active membership/assignment evidence even when
-- the target organization/workspace is currently suspended. This trusted NOLOGIN
-- projection reads only active memberships/assignments; it never authorizes a mutation.
GRANT USAGE ON SCHEMA identity TO eaag_s051_governance_read;
GRANT EXECUTE ON FUNCTION identity.context_session(text) TO eaag_s051_governance_read;
GRANT SELECT ON organization.organization_memberships,
 organization.workspace_memberships TO eaag_s051_governance_read;
CREATE POLICY fp005_management_roles_read ON organization.organization_memberships
 FOR SELECT TO eaag_s051_governance_read USING(true);
CREATE POLICY fp005_management_roles_read ON organization.workspace_memberships
 FOR SELECT TO eaag_s051_governance_read USING(true);
CREATE FUNCTION governance.fp005_context_roles_any_state(
 p_digest text,p_org text,p_ws text)
RETURNS TABLE(assignment_id varchar,principal_id varchar,assignment_version bigint,
 role_id varchar,role_version bigint,permissions jsonb)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.version,r.role_id,r.version,
 (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,'scope',p.scope_type)
  ORDER BY rp.permission_id) FROM governance.role_permissions rp
  LEFT JOIN governance.permissions p ON p.permission_id=rp.permission_id
   AND p.scope_type=rp.scope_type
  WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id)
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m
  ON m.principal_id=auth.principal_id AND m.organization_id=p_org AND m.status='active'
 JOIN governance.assignments a ON a.organization_id=p_org
  AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  AND a.scope_type=CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END
  AND a.workspace_id IS NOT DISTINCT FROM p_ws
 JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
  AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id
 WHERE p_digest ~ '^[0-9a-f]{64}$' AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
  AND (p_ws IS NULL OR (p_ws ~ '^[a-z][a-z0-9._-]{0,127}$'
   AND EXISTS(SELECT 1 FROM organization.workspace_memberships wm
    WHERE wm.organization_id=p_org AND wm.workspace_id=p_ws
     AND wm.principal_id=m.principal_id AND wm.status='active')))
 ORDER BY a.assignment_id
$$;
ALTER FUNCTION governance.fp005_context_roles_any_state(text,text,text)
 OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.fp005_context_roles_any_state(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_context_roles_any_state(text,text,text)
 TO eaag_fp005_approval_owner;
CREATE FUNCTION governance.fp005_management_actor_allowed(
 p_session text,p_actor text,p_operation text,p_org text,p_ws text)
RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE required text;
BEGIN
 IF p_session IS NULL OR p_session !~ '^[0-9a-f]{64}$'
  OR p_actor IS NULL OR p_actor !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_operation IS NULL THEN
  RETURN false;
 END IF;
 IF NOT EXISTS(SELECT 1 FROM identity.context_session(p_session) s
  WHERE s.principal_id=p_actor AND s.principal_type='human-user') THEN
  RETURN false;
 END IF;
 IF NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(p_actor) p
  WHERE p.status='active' AND p.principal_type='human-user') THEN
  RETURN false;
 END IF;
 IF p_operation IN ('organization.create','organization.initial-administration') THEN
  RETURN EXISTS(SELECT 1 FROM governance.initial_platform_assignments a
   JOIN governance.platform_roles r ON r.role_id=a.role_id AND r.scope_type='platform'
   WHERE a.principal_id=p_actor AND a.principal_type='human-user'
    AND a.status='active' AND a.scope_type='platform'
    AND r.permissions ? 'organization.create');
 END IF;
 IF p_org IS NULL OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$' THEN RETURN false; END IF;
 IF p_operation='workspace.create' THEN
  IF p_ws IS NOT NULL THEN RETURN false; END IF;
  RETURN EXISTS(SELECT 1 FROM governance.fp005_context_roles_any_state(p_session,p_org,NULL) c
   CROSS JOIN LATERAL jsonb_array_elements(c.permissions) item
   WHERE item->>'action'='workspace.create' AND item->>'scope'='organization');
 END IF;
 IF p_operation IN ('organization.update','organization.settings.update',
  'organization.suspend','organization.reactivate') THEN
  IF p_ws IS NOT NULL THEN RETURN false; END IF;
  required:=CASE p_operation WHEN 'organization.settings.update' THEN 'organization.update'
   ELSE p_operation END;
  RETURN EXISTS(SELECT 1 FROM governance.fp005_context_roles_any_state(p_session,p_org,NULL) c
   CROSS JOIN LATERAL jsonb_array_elements(c.permissions) item
   WHERE item->>'action'=required AND item->>'scope'='organization');
 END IF;
 IF p_operation IN ('workspace.update','workspace.settings.update',
  'workspace.suspend','workspace.reactivate') THEN
  IF p_ws IS NULL OR p_ws !~ '^[a-z][a-z0-9._-]{0,127}$' THEN RETURN false; END IF;
  required:=CASE p_operation WHEN 'workspace.settings.update' THEN 'workspace.update'
   ELSE p_operation END;
  RETURN EXISTS(SELECT 1 FROM governance.fp005_context_roles_any_state(p_session,p_org,p_ws) c
   CROSS JOIN LATERAL jsonb_array_elements(c.permissions) item
   WHERE item->>'action'=required AND item->>'scope'='workspace');
 END IF;
 RETURN false;
END $$;
ALTER FUNCTION governance.fp005_management_actor_allowed(text,text,text,text,text)
 OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION governance.fp005_management_actor_allowed(text,text,text,text,text)
 FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_management_actor_allowed(text,text,text,text,text)
 TO eaag_fp005_approval_owner;

-- 4. Bound authoritative approval issuance ------------------------------------------
CREATE FUNCTION governance.fp005_issue_management_approval_bound(
 p_approval text,p_intent text,p_actor text,p_actor_type text,p_operator text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,p_correlation text,
 p_payload_digest text,p_session text,p_issued timestamptz,p_expires timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE value text;
BEGIN
 IF session_user<>'eaag_fp005_operator'
  OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'operator issuance boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_operation IS NULL OR p_operation NOT IN (
  'organization.create','organization.initial-administration','organization.update',
  'organization.settings.update','organization.suspend','organization.reactivate',
  'workspace.create','workspace.update','workspace.settings.update',
  'workspace.suspend','workspace.reactivate') THEN
  RAISE EXCEPTION 'unsupported management approval operation' USING ERRCODE='42501';
 END IF;
 FOREACH value IN ARRAY ARRAY[p_approval,p_intent,p_actor,p_operator,p_subject,
  p_policy,p_correlation] LOOP
  IF value IS NULL OR value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid approval identifier' USING ERRCODE='23514';
  END IF;
 END LOOP;
 IF p_actor_type IS DISTINCT FROM 'human-user'
  OR p_payload_digest IS NULL OR p_payload_digest !~ '^[0-9a-f]{64}$'
  OR p_session IS NULL OR p_session !~ '^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION 'invalid approval authority binding' USING ERRCODE='23514';
 END IF;
 IF p_org IS NOT NULL AND p_org !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  RAISE EXCEPTION 'invalid approval organization' USING ERRCODE='23514';
 END IF;
 IF p_ws IS NOT NULL AND p_ws !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  RAISE EXCEPTION 'invalid approval workspace' USING ERRCODE='23514';
 END IF;
 IF p_operation='organization.create' AND (p_org IS NOT NULL OR p_ws IS NOT NULL) THEN
  RAISE EXCEPTION 'invalid platform approval scope' USING ERRCODE='23514';
 END IF;
 IF p_operation='workspace.create' AND (p_org IS NULL OR p_ws IS NOT NULL) THEN
  RAISE EXCEPTION 'invalid workspace-create approval scope' USING ERRCODE='23514';
 END IF;
 IF p_operation IN ('organization.update','organization.settings.update',
  'organization.suspend','organization.reactivate') AND (p_org IS NULL OR p_ws IS NOT NULL) THEN
  RAISE EXCEPTION 'invalid organization approval scope' USING ERRCODE='23514';
 END IF;
 IF p_operation IN ('workspace.update','workspace.settings.update',
  'workspace.suspend','workspace.reactivate') AND (p_org IS NULL OR p_ws IS NULL) THEN
  RAISE EXCEPTION 'invalid workspace approval scope' USING ERRCODE='23514';
 END IF;
 IF p_issued IS NULL OR p_expires IS NULL OR NOT isfinite(p_issued) OR NOT isfinite(p_expires)
  OR p_issued>=p_expires OR p_expires>clock_timestamp()+interval '1 day' THEN
  RAISE EXCEPTION 'invalid approval validity' USING ERRCODE='23514';
 END IF;
 IF p_actor=p_operator THEN
  RAISE EXCEPTION 'actor and operator must differ' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(p_actor) p
  WHERE p.status='active' AND p.principal_type='human-user')
  OR NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(p_operator) p
  WHERE p.status='active' AND p.principal_type='human-user')
  OR NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(p_subject) p
  WHERE p.status='active' AND p.principal_type='human-user') THEN
  RAISE EXCEPTION 'inactive approval principal' USING ERRCODE='23514';
 END IF;
 IF NOT governance.fp005_management_actor_allowed(
  p_session,p_actor,p_operation,p_org,p_ws) THEN
  RAISE EXCEPTION 'actor lacks authoritative management authority' USING ERRCODE='42501';
 END IF;
 INSERT INTO governance.fp005_management_intents(
  intent_id,approval_id,actor_id,actor_type,operator_id,subject_id,operation,
  organization_id,workspace_id,policy_ref,correlation_ref,payload_digest,
  actor_session_digest,issued_at,expires_at)
 VALUES(p_intent,p_approval,p_actor,p_actor_type,p_operator,p_subject,p_operation,
  p_org,p_ws,p_policy,p_correlation,p_payload_digest,p_session,p_issued,p_expires);
 INSERT INTO governance.fp005_management_approvals(
  approval_id,actor_id,actor_type,operator_id,subject_id,operation,organization_id,
  workspace_id,policy_ref,correlation_ref,issued_at,expires_at,intent_id,
  payload_digest,actor_session_digest)
 VALUES(p_approval,p_actor,p_actor_type,p_operator,p_subject,p_operation,p_org,p_ws,
  p_policy,p_correlation,p_issued,p_expires,p_intent,p_payload_digest,p_session);
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_issue_management_approval_bound(
 text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION governance.fp005_issue_management_approval_bound(
 text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_issue_management_approval_bound(
 text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 TO eaag_fp005_operator;

-- 5. Atomic independent verification/consumption (execution boundary only) ----------
CREATE FUNCTION governance.fp005_begin_management_execution(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,p_payload_digest text)
RETURNS TABLE(correlation_ref text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE a governance.fp005_management_approvals%ROWTYPE;
 i governance.fp005_management_intents%ROWTYPE;
 stamp timestamptz:=clock_timestamp();
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'management execution boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_approval IS NULL OR p_intent IS NULL OR p_payload_digest IS NULL
  OR p_approval !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_intent !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_payload_digest !~ '^[0-9a-f]{64}$'
  OR p_actor_type IS DISTINCT FROM 'human-user' THEN
  RAISE EXCEPTION 'invalid management execution binding' USING ERRCODE='23514';
 END IF;
 SELECT * INTO a FROM governance.fp005_management_approvals
  WHERE approval_id=p_approval FOR UPDATE;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'approval unavailable' USING ERRCODE='23514';
 END IF;
 SELECT * INTO i FROM governance.fp005_management_intents
  WHERE approval_id=p_approval AND intent_id=p_intent FOR UPDATE;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'durable intent unavailable' USING ERRCODE='23514';
 END IF;
 IF a.intent_id IS DISTINCT FROM i.intent_id
  OR a.actor_id IS DISTINCT FROM p_actor OR a.actor_type IS DISTINCT FROM p_actor_type
  OR a.subject_id IS DISTINCT FROM p_subject OR a.operation IS DISTINCT FROM p_operation
  OR a.organization_id IS DISTINCT FROM p_org OR a.workspace_id IS DISTINCT FROM p_ws
  OR a.policy_ref IS DISTINCT FROM p_policy
  OR a.payload_digest IS DISTINCT FROM p_payload_digest
  OR a.actor_session_digest IS DISTINCT FROM p_session
  OR i.intent_id IS DISTINCT FROM p_intent OR i.actor_id IS DISTINCT FROM a.actor_id
  OR i.actor_type IS DISTINCT FROM a.actor_type OR i.operator_id IS DISTINCT FROM a.operator_id
  OR i.subject_id IS DISTINCT FROM a.subject_id OR i.operation IS DISTINCT FROM a.operation
  OR i.organization_id IS DISTINCT FROM a.organization_id
  OR i.workspace_id IS DISTINCT FROM a.workspace_id OR i.policy_ref IS DISTINCT FROM a.policy_ref
  OR i.correlation_ref IS DISTINCT FROM a.correlation_ref
  OR i.payload_digest IS DISTINCT FROM a.payload_digest
  OR i.actor_session_digest IS DISTINCT FROM a.actor_session_digest
  OR i.issued_at IS DISTINCT FROM a.issued_at OR i.expires_at IS DISTINCT FROM a.expires_at THEN
  RAISE EXCEPTION 'approval or durable intent binding mismatch' USING ERRCODE='23514';
 END IF;
 IF a.revoked OR i.revoked OR a.consumed OR i.consumed THEN
  RAISE EXCEPTION 'approval consumed or revoked' USING ERRCODE='23514';
 END IF;
 IF a.expires_at<=stamp OR i.expires_at<=stamp OR a.issued_at>stamp OR i.issued_at>stamp THEN
  RAISE EXCEPTION 'approval or durable intent outside validity' USING ERRCODE='23514';
 END IF;
 IF a.actor_id=a.operator_id OR NOT EXISTS(
  SELECT 1 FROM identity.principal_eligibility(a.operator_id) p
  WHERE p.status='active' AND p.principal_type='human-user')
  OR NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(a.subject_id) p
  WHERE p.status='active' AND p.principal_type='human-user') THEN
  RAISE EXCEPTION 'approval principal invalid' USING ERRCODE='23514';
 END IF;
 IF NOT governance.fp005_management_actor_allowed(
  p_session,p_actor,p_operation,p_org,p_ws) THEN
  RAISE EXCEPTION 'authoritative management authority unavailable' USING ERRCODE='42501';
 END IF;
 UPDATE governance.fp005_management_approvals
  SET consumed=true,consumed_at=stamp WHERE approval_id=p_approval;
 UPDATE governance.fp005_management_intents
  SET consumed=true,consumed_at=stamp WHERE approval_id=p_approval AND intent_id=p_intent;
 RETURN QUERY SELECT a.correlation_ref::text;
END $$;
ALTER FUNCTION governance.fp005_begin_management_execution(
 text,text,text,text,text,text,text,text,text,text,text)
 OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION governance.fp005_begin_management_execution(
 text,text,text,text,text,text,text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_begin_management_execution(
 text,text,text,text,text,text,text,text,text,text,text) TO eaag_fp005_execution_owner;

-- 6. Execution-owner helpers and least-privilege data access ------------------------
GRANT USAGE ON SCHEMA identity,organization,governance,audit, s02_migrations
 TO eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text),
 organization.valid_timezone(text),organization.valid_policy_refs(jsonb)
 TO eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION audit.fp005_append_management(
 text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)
 TO eaag_fp005_execution_owner;
GRANT SELECT,INSERT,UPDATE ON organization.organizations,organization.workspaces
 TO eaag_fp005_execution_owner;
GRANT SELECT,INSERT ON organization.organization_memberships,
 organization.workspace_memberships TO eaag_fp005_execution_owner;
GRANT SELECT,INSERT ON governance.roles,governance.role_permissions,
 governance.assignments TO eaag_fp005_execution_owner;
GRANT SELECT ON governance.permissions TO eaag_fp005_execution_owner;
GRANT SELECT,INSERT ON audit.events,audit.outbox TO eaag_fp005_execution_owner;
GRANT USAGE,SELECT ON SEQUENCE audit.audit_sequence TO eaag_fp005_execution_owner;

-- Scope RLS policies are transaction-local selection only, written by the verified
-- SECURITY DEFINER entrypoints. Management cannot set these as authority (no table
-- privilege/role membership); every authoritative check runs before selecting scope.
CREATE POLICY fp005_execution_scope_read ON organization.organizations
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON organization.organizations
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_update ON organization.organizations
 FOR UPDATE TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''))
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON organization.workspaces
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON organization.workspaces
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_update ON organization.workspaces
 FOR UPDATE TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''))
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON organization.organization_memberships
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON organization.organization_memberships
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON organization.workspace_memberships
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON organization.workspace_memberships
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON governance.roles
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON governance.roles
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON governance.role_permissions
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON governance.role_permissions
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_read ON governance.assignments
 FOR SELECT TO eaag_fp005_execution_owner
 USING (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_scope_insert ON governance.assignments
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY fp005_execution_platform_audit_read ON audit.events
 FOR SELECT TO eaag_fp005_execution_owner
 USING (scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL);
CREATE POLICY fp005_execution_platform_audit_insert ON audit.events
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (scope_type='platform' AND organization_id IS NULL AND workspace_id IS NULL
  AND schema_version='v1alpha1');
CREATE POLICY fp005_execution_platform_outbox_read ON audit.outbox
 FOR SELECT TO eaag_fp005_execution_owner
 USING (EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
  AND e.scope_type='platform' AND e.organization_id IS NULL));
CREATE POLICY fp005_execution_platform_outbox_insert ON audit.outbox
 FOR INSERT TO eaag_fp005_execution_owner
 WITH CHECK (delivery_state='pending' AND attempts=0
  AND EXISTS(SELECT 1 FROM audit.events e WHERE e.audit_event_id=outbox.audit_event_id
  AND e.scope_type='platform' AND e.organization_id IS NULL));

CREATE FUNCTION governance.fp005_management_payload_digest(p_parts text[])
RETURNS text LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT encode(sha256(convert_to(array_to_string(ARRAY(
  SELECT coalesce(v,'<null>') FROM unnest(p_parts) WITH ORDINALITY AS t(v,n) ORDER BY n
 ), chr(31)),'UTF8')),'hex')
$$;
ALTER FUNCTION governance.fp005_management_payload_digest(text[])
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_management_payload_digest(text[]) FROM PUBLIC;

CREATE FUNCTION governance.fp005_append_execution_audit(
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
 SELECT integrity_digest INTO previous FROM audit.events
  WHERE scope_type='platform' ORDER BY sequence DESC LIMIT 1;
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

-- 7. Bounded execution entrypoints ---------------------------------------------------
CREATE FUNCTION governance.fp005_execute_organization_create(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_org_id text,p_workspace_id text,p_name text,p_timezone text,p_locale text,
 p_retention text,p_locality text,p_role_org text,p_role_ws text,
 p_assignment_org text,p_assignment_ws text,p_now timestamptz,p_request_id text,
 p_event_create text,p_event_workspace text,p_event_admin text,
 p_digest_create text,p_digest_workspace text,p_digest_admin text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operation NOT IN ('organization.create','organization.initial-administration') THEN
  RAISE EXCEPTION 'organized management execution denied' USING ERRCODE='42501';
 END IF;
 IF p_now IS NULL OR NOT isfinite(p_now) THEN
  RAISE EXCEPTION 'invalid execution timestamp' USING ERRCODE='23514';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'organization.execution',p_operation,p_org,p_ws,p_policy,p_org_id,p_workspace_id,
  p_name,p_timezone,p_locale,p_retention,p_locality,p_role_org,p_role_ws,
  p_assignment_org,p_assignment_ws,p_request_id,p_event_create,p_event_workspace,
  p_event_admin]);
 SELECT b.correlation_ref INTO correlation
  FROM governance.fp005_begin_management_execution(
   p_approval,p_intent,p_session,p_actor,p_actor_type,p_subject,p_operation,
   p_org,p_ws,p_policy,computed) b;
 IF p_org_id IS NULL OR p_workspace_id IS NULL
  OR p_org_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_workspace_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_name IS NULL OR length(p_name) NOT BETWEEN 1 AND 512
  OR p_timezone IS NULL OR NOT organization.valid_timezone(p_timezone)
  OR p_locale IS NULL OR length(p_locale) NOT BETWEEN 1 AND 512
  OR (p_retention IS NOT NULL AND NOT organization.valid_identifier(p_retention))
  OR (p_locality IS NOT NULL AND NOT organization.valid_identifier(p_locality)) THEN
  RAISE EXCEPTION 'invalid organization execution payload' USING ERRCODE='23514';
 END IF;
 IF p_role_org IS NULL OR p_role_ws IS NULL OR p_assignment_org IS NULL
  OR p_assignment_ws IS NULL OR (SELECT count(DISTINCT v) FROM unnest(ARRAY[
   p_role_org,p_role_ws,p_assignment_org,p_assignment_ws]) v)<>4 THEN
  RAISE EXCEPTION 'invalid initial grant identities' USING ERRCODE='23514';
 END IF;
 PERFORM set_config('eaag.organization_id',p_org_id,true);
 IF p_operation='organization.create' THEN
  IF p_subject IS NULL OR p_actor_type<>'human-user' THEN
   RAISE EXCEPTION 'initial administrator unavailable' USING ERRCODE='23514';
  END IF;
  INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,
   status,version,created_at,updated_at,business_timezone,locale,retention_policy_ref,
   locality_policy_ref)
  VALUES(p_org_id,p_name,p_subject,'human-user','active',1,p_now,p_now,
   p_timezone,p_locale,p_retention,p_locality);
  INSERT INTO organization.workspaces(organization_id,workspace_id,name,owner_id,owner_type,
   status,version,created_at,updated_at,business_timezone,policy_refs)
  VALUES(p_org_id,p_workspace_id,'Default Workspace',p_subject,'human-user','active',1,
   p_now,p_now,NULL,'[]'::jsonb);
 ELSIF NOT EXISTS(SELECT 1 FROM organization.organizations o
   JOIN organization.workspaces w USING(organization_id)
   WHERE o.organization_id=p_org_id AND w.workspace_id=p_workspace_id
    AND o.owner_id=p_subject AND w.owner_id=p_subject
    AND o.owner_type='human-user' AND w.owner_type='human-user'
    AND o.status='active' AND w.status='active' AND o.version=1 AND w.version=1
    AND w.name='Default Workspace' AND w.business_timezone IS NULL
    AND w.policy_refs='[]'::jsonb)
  OR EXISTS(SELECT 1 FROM organization.workspaces w WHERE w.organization_id=p_org_id
   AND w.workspace_id<>p_workspace_id)
  OR EXISTS(SELECT 1 FROM organization.organization_memberships m
   WHERE m.organization_id=p_org_id)
  OR EXISTS(SELECT 1 FROM organization.workspace_memberships m
   WHERE m.organization_id=p_org_id)
  OR EXISTS(SELECT 1 FROM governance.roles r WHERE r.organization_id=p_org_id)
  OR EXISTS(SELECT 1 FROM governance.assignments a WHERE a.organization_id=p_org_id) THEN
  RAISE EXCEPTION 'initial administration target unavailable' USING ERRCODE='23514';
 END IF;
 IF p_operation='organization.create' THEN
  INSERT INTO organization.organization_memberships(organization_id,principal_id,status,version)
  VALUES(p_org_id,p_subject,'active',1);
  INSERT INTO organization.workspace_memberships(organization_id,workspace_id,principal_id,
   status,version) VALUES(p_org_id,p_workspace_id,p_subject,'active',1);
  INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version)
  VALUES(p_org_id,p_role_org,'Explicit initial management','organization',NULL,1),
   (p_org_id,p_role_ws,'Explicit initial management','workspace',p_workspace_id,1);
  INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type)
  VALUES
   (p_org_id,p_role_org,'organization.list','organization'),
   (p_org_id,p_role_org,'organization.read','organization'),
   (p_org_id,p_role_org,'organization.update','organization'),
   (p_org_id,p_role_org,'organization.suspend','organization'),
   (p_org_id,p_role_org,'organization.reactivate','organization'),
   (p_org_id,p_role_org,'workspace.create','organization'),
   (p_org_id,p_role_org,'workspace.list','organization'),
   (p_org_id,p_role_ws,'workspace.read','workspace'),
   (p_org_id,p_role_ws,'workspace.update','workspace'),
   (p_org_id,p_role_ws,'workspace.suspend','workspace'),
   (p_org_id,p_role_ws,'workspace.reactivate','workspace');
  INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,
   role_id,scope_type,workspace_id,version,status)
  VALUES(p_org_id,p_assignment_org,p_subject,'human-user',p_role_org,'organization',NULL,1,'active'),
   (p_org_id,p_assignment_ws,p_subject,'human-user',p_role_ws,'workspace',p_workspace_id,1,'active');
  PERFORM governance.fp005_append_execution_audit(
   p_event_create,p_now,p_actor,'organization.create',p_request_id,correlation,
   p_org_id,'organization','v1',p_digest_create);
  PERFORM governance.fp005_append_execution_audit(
   p_event_workspace,p_now,p_actor,'workspace.create',p_request_id,correlation,
   p_workspace_id,'workspace','v1',p_digest_workspace);
  PERFORM governance.fp005_append_execution_audit(
   p_event_admin,p_now,p_actor,'organization.initial-administration',p_request_id,correlation,
   p_subject,'principal',NULL,p_digest_admin);
 ELSE
  INSERT INTO organization.organization_memberships(organization_id,principal_id,status,version)
  VALUES(p_org_id,p_subject,'active',1);
  INSERT INTO organization.workspace_memberships(organization_id,workspace_id,principal_id,
   status,version) VALUES(p_org_id,p_workspace_id,p_subject,'active',1);
  INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version)
  VALUES(p_org_id,p_role_org,'Explicit initial management','organization',NULL,1),
   (p_org_id,p_role_ws,'Explicit initial management','workspace',p_workspace_id,1);
  INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type)
  VALUES
   (p_org_id,p_role_org,'organization.list','organization'),
   (p_org_id,p_role_org,'organization.read','organization'),
   (p_org_id,p_role_org,'organization.update','organization'),
   (p_org_id,p_role_org,'organization.suspend','organization'),
   (p_org_id,p_role_org,'organization.reactivate','organization'),
   (p_org_id,p_role_org,'workspace.create','organization'),
   (p_org_id,p_role_org,'workspace.list','organization'),
   (p_org_id,p_role_ws,'workspace.read','workspace'),
   (p_org_id,p_role_ws,'workspace.update','workspace'),
   (p_org_id,p_role_ws,'workspace.suspend','workspace'),
   (p_org_id,p_role_ws,'workspace.reactivate','workspace');
  INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,
   role_id,scope_type,workspace_id,version,status)
  VALUES(p_org_id,p_assignment_org,p_subject,'human-user',p_role_org,'organization',NULL,1,'active'),
   (p_org_id,p_assignment_ws,p_subject,'human-user',p_role_ws,'workspace',p_workspace_id,1,'active');
  PERFORM governance.fp005_append_execution_audit(
   p_event_admin,p_now,p_actor,'organization.initial-administration',p_request_id,correlation,
   p_subject,'principal',NULL,p_digest_admin);
 END IF;
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_execute_organization_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,text,timestamptz,text,text,text,text,text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_execute_organization_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,text,timestamptz,text,text,text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_execute_organization_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,
 text,text,text,text,timestamptz,text,text,text,text,text,text,text) TO eaag_fp005_management;

CREATE FUNCTION governance.fp005_execute_organization_update(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_expected bigint,p_now timestamptz,p_name text,p_timezone text,p_locale text,
 p_retention text,p_locality text,p_request_id text,p_event_id text,p_event_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text;
 cur organization.organizations%ROWTYPE;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operation NOT IN ('organization.update','organization.settings.update',
   'organization.suspend','organization.reactivate')
  OR p_org IS NULL OR p_ws IS NOT NULL
  OR p_expected IS NULL OR p_expected<1
  OR p_now IS NULL OR NOT isfinite(p_now) THEN
  RAISE EXCEPTION 'organization update execution denied' USING ERRCODE='42501';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'organization.execution',p_operation,p_org,p_policy,p_expected::text,
  p_name,p_timezone,p_locale,p_retention,p_locality,p_request_id,p_event_id]);
 SELECT b.correlation_ref INTO correlation
  FROM governance.fp005_begin_management_execution(
   p_approval,p_intent,p_session,p_actor,p_actor_type,p_subject,p_operation,
   p_org,p_ws,p_policy,computed) b;
 PERFORM set_config('eaag.organization_id',p_org,true);
 SELECT * INTO cur FROM organization.organizations
  WHERE organization_id=p_org FOR UPDATE;
 IF NOT FOUND OR cur.version<>p_expected OR p_now<cur.updated_at THEN
  RAISE EXCEPTION 'organization unavailable or revision conflict' USING ERRCODE='40001';
 END IF;
 IF p_operation='organization.update' THEN
  IF cur.status<>'active' OR p_name IS NULL OR p_name=cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR p_locale IS DISTINCT FROM cur.locale
   OR p_retention IS DISTINCT FROM cur.retention_policy_ref
   OR p_locality IS DISTINCT FROM cur.locality_policy_ref THEN
   RAISE EXCEPTION 'invalid organization rename payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.organizations SET name=p_name,version=p_expected+1,
   updated_at=p_now WHERE organization_id=p_org AND version=p_expected;
 ELSIF p_operation='organization.settings.update' THEN
  IF p_name IS DISTINCT FROM cur.name OR p_timezone IS NULL OR p_locale IS NULL
   OR (p_retention IS NOT NULL AND NOT organization.valid_identifier(p_retention))
   OR (p_locality IS NOT NULL AND NOT organization.valid_identifier(p_locality))
   OR NOT organization.valid_timezone(p_timezone)
   OR (p_timezone=cur.business_timezone AND p_locale=cur.locale
    AND p_retention IS NOT DISTINCT FROM cur.retention_policy_ref
    AND p_locality IS NOT DISTINCT FROM cur.locality_policy_ref) THEN
   RAISE EXCEPTION 'invalid organization settings payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.organizations SET business_timezone=p_timezone,locale=p_locale,
   retention_policy_ref=p_retention,locality_policy_ref=p_locality,
   version=p_expected+1,updated_at=p_now
   WHERE organization_id=p_org AND version=p_expected;
 ELSIF p_operation='organization.suspend' THEN
  IF cur.status<>'active' OR p_name IS DISTINCT FROM cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR p_locale IS DISTINCT FROM cur.locale
   OR p_retention IS DISTINCT FROM cur.retention_policy_ref
   OR p_locality IS DISTINCT FROM cur.locality_policy_ref THEN
   RAISE EXCEPTION 'invalid organization suspend payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.organizations SET status='suspended',version=p_expected+1,
   updated_at=p_now WHERE organization_id=p_org AND version=p_expected;
 ELSE
  IF cur.status<>'suspended' OR p_name IS DISTINCT FROM cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR p_locale IS DISTINCT FROM cur.locale
   OR p_retention IS DISTINCT FROM cur.retention_policy_ref
   OR p_locality IS DISTINCT FROM cur.locality_policy_ref THEN
   RAISE EXCEPTION 'invalid organization reactivate payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.organizations SET status='active',version=p_expected+1,
   updated_at=p_now WHERE organization_id=p_org AND version=p_expected;
 END IF;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'organization revision conflict' USING ERRCODE='40001';
 END IF;
 PERFORM governance.fp005_append_execution_audit(
  p_event_id,p_now,p_actor,p_operation,p_request_id,correlation,p_org,
  'organization','v'||(p_expected+1)::text,p_event_digest);
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_execute_organization_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_execute_organization_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_execute_organization_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text,text,text) TO eaag_fp005_management;

CREATE FUNCTION governance.fp005_execute_workspace_create(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_workspace_id text,p_name text,p_timezone text,p_policy_refs text,p_now timestamptz,
 p_request_id text,p_event_id text,p_event_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text; refs jsonb;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operation<>'workspace.create' OR p_org IS NULL OR p_ws IS NOT NULL
  OR p_workspace_id IS NULL OR p_workspace_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_name IS NULL OR length(p_name) NOT BETWEEN 1 AND 512
  OR p_policy_refs IS NULL OR p_now IS NULL OR NOT isfinite(p_now) THEN
  RAISE EXCEPTION 'workspace create execution denied' USING ERRCODE='42501';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'workspace.execution',p_operation,p_org,p_policy,p_workspace_id,p_name,p_timezone,
  p_policy_refs,p_request_id,p_event_id]);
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
 INSERT INTO organization.workspaces(organization_id,workspace_id,name,owner_id,owner_type,
  status,version,created_at,updated_at,business_timezone,policy_refs)
 VALUES(p_org,p_workspace_id,p_name,p_subject,'human-user','active',1,p_now,p_now,
  p_timezone,refs);
 PERFORM governance.fp005_append_execution_audit(
  p_event_id,p_now,p_actor,'workspace.create',p_request_id,correlation,
  p_workspace_id,'workspace','v1',p_event_digest);
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text) TO eaag_fp005_management;

CREATE FUNCTION governance.fp005_execute_workspace_update(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_expected bigint,p_now timestamptz,p_name text,p_timezone text,p_policy_refs text,
 p_request_id text,p_event_id text,p_event_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text; refs jsonb;
 cur organization.workspaces%ROWTYPE; org_status varchar;
BEGIN
 IF session_user<>'eaag_fp005_management'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operation NOT IN ('workspace.update','workspace.settings.update',
   'workspace.suspend','workspace.reactivate')
  OR p_org IS NULL OR p_ws IS NULL OR p_expected IS NULL OR p_expected<1
  OR p_now IS NULL OR NOT isfinite(p_now) THEN
  RAISE EXCEPTION 'workspace update execution denied' USING ERRCODE='42501';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'workspace.execution',p_operation,p_org,p_policy,p_ws,p_expected::text,p_name,
  p_timezone,p_policy_refs,p_request_id,p_event_id]);
 SELECT b.correlation_ref INTO correlation
  FROM governance.fp005_begin_management_execution(
   p_approval,p_intent,p_session,p_actor,p_actor_type,p_subject,p_operation,
   p_org,p_ws,p_policy,computed) b;
 PERFORM set_config('eaag.organization_id',p_org,true);
 SELECT status INTO org_status FROM organization.organizations
  WHERE organization_id=p_org FOR UPDATE;
 IF NOT FOUND OR org_status<>'active' THEN
  RAISE EXCEPTION 'active owning organization required' USING ERRCODE='40001';
 END IF;
 SELECT * INTO cur FROM organization.workspaces
  WHERE organization_id=p_org AND workspace_id=p_ws FOR UPDATE;
 IF NOT FOUND OR cur.version<>p_expected OR p_now<cur.updated_at THEN
  RAISE EXCEPTION 'workspace unavailable or revision conflict' USING ERRCODE='40001';
 END IF;
 IF p_policy_refs IS NULL THEN
  refs:=cur.policy_refs;
 ELSE
  refs:=p_policy_refs::jsonb;
  IF NOT organization.valid_policy_refs(refs) THEN
   RAISE EXCEPTION 'invalid workspace policy references' USING ERRCODE='23514';
  END IF;
 END IF;
 IF p_timezone IS NOT NULL AND NOT organization.valid_timezone(p_timezone) THEN
  RAISE EXCEPTION 'invalid workspace timezone' USING ERRCODE='23514';
 END IF;
 IF p_operation='workspace.update' THEN
  IF cur.status<>'active' OR p_name IS NULL OR p_name=cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR p_policy_refs IS NULL OR refs IS DISTINCT FROM cur.policy_refs THEN
   RAISE EXCEPTION 'invalid workspace rename payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET name=p_name,version=p_expected+1,updated_at=p_now
   WHERE organization_id=p_org AND workspace_id=p_ws AND version=p_expected;
 ELSIF p_operation='workspace.settings.update' THEN
  IF cur.status<>'active' OR p_name IS DISTINCT FROM cur.name
   OR p_policy_refs IS NULL
   OR (p_timezone IS NOT DISTINCT FROM cur.business_timezone
    AND refs IS NOT DISTINCT FROM cur.policy_refs) THEN
   RAISE EXCEPTION 'invalid workspace settings payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET business_timezone=p_timezone,policy_refs=refs,
   version=p_expected+1,updated_at=p_now
   WHERE organization_id=p_org AND workspace_id=p_ws AND version=p_expected;
 ELSIF p_operation='workspace.suspend' THEN
  IF cur.status<>'active' OR p_name IS DISTINCT FROM cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR refs IS DISTINCT FROM cur.policy_refs THEN
   RAISE EXCEPTION 'invalid workspace suspend payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET status='suspended',version=p_expected+1,
   updated_at=p_now WHERE organization_id=p_org AND workspace_id=p_ws
   AND version=p_expected;
 ELSE
  IF cur.status<>'suspended' OR p_name IS DISTINCT FROM cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR refs IS DISTINCT FROM cur.policy_refs THEN
   RAISE EXCEPTION 'invalid workspace reactivate payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET status='active',version=p_expected+1,
   updated_at=p_now WHERE organization_id=p_org AND workspace_id=p_ws
   AND version=p_expected;
 END IF;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'workspace revision conflict' USING ERRCODE='40001';
 END IF;
 PERFORM governance.fp005_append_execution_audit(
  p_event_id,p_now,p_actor,p_operation,p_request_id,correlation,p_ws,
  'workspace','v'||(p_expected+1)::text,p_event_digest);
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_execute_workspace_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text)
 OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_execute_workspace_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_execute_workspace_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text) TO eaag_fp005_management;

-- 8. Authoritative readiness predicate (replaces fp005_006 contract) ----------------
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
    OR (p.pronamespace='audit'::regnamespace AND p.proname='fp005_append_management'))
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
 RETURN true;
END $$;
ALTER FUNCTION organization.fp005_management_allowed() OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION organization.fp005_management_allowed() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.fp005_management_allowed() TO eaag_s03_identity;
