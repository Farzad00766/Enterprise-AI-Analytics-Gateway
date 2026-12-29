-- P01 unaccepted H07 successor CANDIDATE, explicitly source-pinned by the installer.
-- Owner validation on a NEW attested isolated target only; retained data is forbidden.
-- H07 corrects missing namespace visibility at the existing enrollment root.
DO $$
BEGIN
 IF (SELECT count(*) FROM s02_migrations.alembic_version) <> 1
 OR (SELECT version_num FROM s02_migrations.alembic_version) IS DISTINCT FROM 'acc01_005'
 OR to_regclass('identity.iam_operation_receipts') IS NOT NULL THEN
  RAISE EXCEPTION 'IAM P01 predecessor mismatch' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint
  WHERE conrelid='organization.organization_memberships'::regclass
   AND conname='organization_memberships_status_check')
 OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint
  WHERE conrelid='organization.workspace_memberships'::regclass
   AND conname='workspace_memberships_status_check') THEN
  RAISE EXCEPTION 'IAM membership constraints unavailable' USING ERRCODE='23514';
 END IF;
END $$;

-- Backward-compatible regional defaults. Historical INSERT statements use
-- explicit columns; no old row identity/status/version/credential is rewritten.
ALTER TABLE identity.principals
 ADD COLUMN locale varchar(2) NOT NULL DEFAULT 'en' CHECK(locale IN ('en','fa')),
 ADD COLUMN business_timezone varchar(512) NOT NULL DEFAULT 'UTC'
 CHECK(organization.valid_timezone(business_timezone));

-- Existing identities, rows, versions, assignments and parent links are unchanged.
ALTER TABLE organization.organization_memberships
 DROP CONSTRAINT organization_memberships_status_check,
 ADD CONSTRAINT organization_memberships_status_check
 CHECK(status IN ('active','suspended','revoked'));
ALTER TABLE organization.workspace_memberships
 DROP CONSTRAINT workspace_memberships_status_check,
 ADD CONSTRAINT workspace_memberships_status_check
 CHECK(status IN ('active','suspended','revoked'));

-- Identity owns the minimal actor-bound receipt ledger; it stores no credentials.
CREATE TABLE identity.iam_operation_receipts (
 actor_id varchar(128) NOT NULL REFERENCES identity.principals ON DELETE RESTRICT,
 operation_id varchar(128) NOT NULL CHECK(organization.valid_identifier(operation_id)),
 receipt jsonb NOT NULL,
 PRIMARY KEY(actor_id,operation_id),
 CHECK(jsonb_typeof(receipt)='object'
  AND receipt ?& ARRAY['operationId','action','scope','principalId','version','outcome','fingerprint']
  AND receipt - ARRAY['operationId','action','scope','principalId','version','outcome','fingerprint']='{}'::jsonb
  AND receipt->>'operationId'=operation_id
  AND receipt->>'outcome'='committed'
  AND jsonb_typeof(receipt->'version')='number'
  AND (receipt->>'version')::bigint > 0
  AND (receipt->>'fingerprint') ~ '^[0-9a-f]{64}$'
  AND jsonb_typeof(receipt->'scope')='object'
  AND receipt->>'action' IN (
   'identity.create','identity.update','identity.suspend','identity.reactivate',
   'identity.sessions.revoke','membership.add','membership.suspend',
   'membership.reactivate','membership.revoke'))
);
ALTER TABLE identity.iam_operation_receipts OWNER TO eaag_s02_owner;
REVOKE ALL ON identity.iam_operation_receipts FROM PUBLIC;
-- Receipt access is capability-only. Identity must not read or forge another
-- actor's receipt by using its ordinary table privileges.
REVOKE ALL ON identity.iam_operation_receipts FROM eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
ALTER TABLE identity.iam_operation_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE identity.iam_operation_receipts FORCE ROW LEVEL SECURITY;
CREATE POLICY iam_receipt_owner ON identity.iam_operation_receipts TO eaag_s02_owner
 USING(true) WITH CHECK(true);
-- No UPDATE/DELETE, no role memberships, no automatic IAM permission grants,
-- no PUBLIC function execution, no existing capability/RLS changes.
-- Revision advancement belongs to the reviewed successor installer, not this file.

-- Fixed P01 Governance authority, separate from the immutable bootstrap grant.
-- There are deliberately no bootstrap rows, wildcard permission arrays,
-- membership grants or runtime write privileges. The controlled enrollment
-- executor and its canonical Audit transaction must be completed before rollout.
CREATE TABLE governance.iam_p01_platform_authorities (
 assignment_id varchar(128) PRIMARY KEY CHECK(organization.valid_identifier(assignment_id)),
 principal_id varchar(128) NOT NULL UNIQUE REFERENCES identity.principals ON DELETE RESTRICT,
 operator_id varchar(128) NOT NULL REFERENCES identity.principals ON DELETE RESTRICT,
 status varchar(16) NOT NULL CHECK(status IN ('active','revoked')),
 version bigint NOT NULL CHECK(version>0),
 CHECK(operator_id<>principal_id)
);
ALTER TABLE governance.iam_p01_platform_authorities OWNER TO eaag_s02_owner;
REVOKE ALL ON governance.iam_p01_platform_authorities FROM PUBLIC;
GRANT SELECT ON governance.iam_p01_platform_authorities TO eaag_s051_governance_read;

-- New catalogue entries are references, never entitlement grants.
INSERT INTO governance.permissions(permission_id,scope_type,action,owner) VALUES
 ('identity.list','platform','identity.list','Identity Management'),
 ('identity.read','platform','identity.read','Identity Management'),
 ('identity.create','platform','identity.create','Identity Management'),
 ('identity.update','platform','identity.update','Identity Management'),
 ('identity.suspend','platform','identity.suspend','Identity Management'),
 ('identity.reactivate','platform','identity.reactivate','Identity Management'),
 ('identity.sessions.read','platform','identity.sessions.read','Identity Management'),
 ('identity.sessions.revoke','platform','identity.sessions.revoke','Identity Management'),
 ('identity.activity.read','platform','identity.activity.read','Identity Management'),
 ('organization.identity.list','organization','organization.identity.list','Identity Management'),
 ('organization.identity.read','organization','organization.identity.read','Identity Management'),
 ('organization.identity.activity.read','organization','organization.identity.activity.read','Identity Management'),
 ('workspace.membership.manage','workspace','workspace.membership.manage','Organization Management');

CREATE FUNCTION governance.iam_p01_platform_permissions(p_digest text)
 RETURNS TABLE(assignment_id varchar,principal_id varchar,assignment_version bigint,permission_id text)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.version,permission_id
 FROM governance.iam_p01_platform_authorities a
 JOIN identity.context_session(p_digest) s ON s.principal_id=a.principal_id
 CROSS JOIN unnest(ARRAY[
  'identity.list','identity.read','identity.create','identity.update',
  'identity.suspend','identity.reactivate','identity.sessions.read',
  'identity.sessions.revoke','identity.activity.read']) permission_id
 WHERE a.status='active' AND s.principal_type='human-user'
 $$;
ALTER FUNCTION governance.iam_p01_platform_permissions(text) OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.iam_p01_platform_permissions(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_platform_permissions(text) TO eaag_s03_identity,eaag_fp005_management;

GRANT EXECUTE ON FUNCTION organization.acc01_membership(text,text,text) TO eaag_s051_governance_read;
CREATE FUNCTION governance.iam_p01_has_permission(
 p_digest text,p_org text,p_ws text,p_action text)
 RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 BEGIN
 IF p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$' OR p_action IS NULL THEN RETURN false; END IF;
 IF p_org IS NULL THEN
  IF p_ws IS NOT NULL THEN RETURN false; END IF;
  RETURN EXISTS(SELECT 1 FROM governance.iam_p01_platform_permissions(p_digest) p
   WHERE p.permission_id=p_action);
 END IF;
 IF p_action NOT IN ('membership.manage','organization.identity.list',
  'organization.identity.read','organization.identity.activity.read','workspace.membership.manage')
 OR NOT EXISTS(SELECT 1 FROM organization.acc01_membership(p_digest,p_org,p_ws) m
  WHERE m.organization_status='active') THEN RETURN false; END IF;
 IF p_ws IS NULL THEN
  RETURN p_action<>'workspace.membership.manage' AND EXISTS(
   SELECT 1 FROM governance.acc01_roles(p_digest,p_org,NULL) r
   CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
   WHERE p->>'id'=p_action AND p->>'scope'='organization');
 END IF;
 RETURN p_action='workspace.membership.manage' AND EXISTS(
  SELECT 1 FROM governance.acc01_workspace_roles(p_digest,p_org,p_ws) r
  CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
  WHERE p->>'id'=p_action AND p->>'scope'='workspace');
 END $$;
ALTER FUNCTION governance.iam_p01_has_permission(text,text,text,text) OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.iam_p01_has_permission(text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_has_permission(text,text,text,text)
 TO eaag_s03_identity,eaag_fp005_management,eaag_s051_organization_read,eaag_s02_owner;

-- Organization-owned current membership projection, including suspended/revoked
-- target records. Current actor authorization always precedes target lookup.
CREATE FUNCTION organization.iam_p01_member(
 p_digest text,p_org text,p_ws text,p_target text,p_action text)
 RETURNS TABLE(principal_id varchar,organization_status varchar,organization_version bigint,
  workspace_status varchar,workspace_version bigint)
 LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 BEGIN
 IF p_action NOT IN ('membership.manage','workspace.membership.manage',
   'organization.identity.list','organization.identity.read','organization.identity.activity.read')
 OR NOT governance.iam_p01_has_permission(p_digest,p_org,p_ws,p_action) THEN
  RAISE EXCEPTION 'scoped identity unavailable' USING ERRCODE='42501';
 END IF;
 RETURN QUERY
 SELECT m.principal_id,m.status,m.version,w.status,w.version
 FROM organization.organization_memberships m
 LEFT JOIN organization.workspace_memberships w ON
  w.organization_id=m.organization_id AND w.principal_id=m.principal_id AND w.workspace_id=p_ws
 WHERE m.organization_id=p_org AND m.principal_id=p_target AND (p_ws IS NULL OR w.workspace_id IS NOT NULL);
 END $$;
ALTER FUNCTION organization.iam_p01_member(text,text,text,text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.iam_p01_member(text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.iam_p01_member(text,text,text,text,text)
 TO eaag_s03_identity,eaag_fp005_management,eaag_s02_owner;

-- Canonical Audit owns activity projection. No actor identity, metadata body,
-- digest, token, policy text or unrelated operational events leave this port.
CREATE FUNCTION audit.iam_p01_activity(p_digest text,p_org text,p_target text)
 RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE old_scope text; result jsonb;
 BEGIN
 old_scope:=current_setting('eaag.organization_id',true);
 IF NOT governance.iam_p01_has_permission(p_digest,p_org,NULL,
  CASE WHEN p_org IS NULL THEN 'identity.activity.read' ELSE 'organization.identity.activity.read' END)
 OR (p_org IS NOT NULL AND NOT EXISTS(
  SELECT 1 FROM organization.iam_p01_member(p_digest,p_org,NULL,p_target,'organization.identity.activity.read'))) THEN
  RAISE EXCEPTION 'identity activity unavailable' USING ERRCODE='42501';
 END IF;
 PERFORM set_config('eaag.organization_id',coalesce(p_org,''),true);
 SELECT jsonb_build_object('items',coalesce(jsonb_agg(item ORDER BY sequence DESC),'[]'::jsonb)) INTO result
 FROM (
  SELECT e.sequence,jsonb_build_object(
   'auditEventId',e.audit_event_id,'occurredAt',e.occurred_at,'action',e.action,'outcome',e.outcome,
   'scope',CASE WHEN p_org IS NULL THEN jsonb_build_object('type','platform')
    ELSE jsonb_build_object('type','organization','organizationId',p_org) END) item
  FROM audit.events e
  WHERE e.scope_type=CASE WHEN p_org IS NULL THEN 'platform' ELSE 'organization' END
   AND e.organization_id IS NOT DISTINCT FROM p_org AND e.workspace_id IS NULL
   AND ((e.resource_kind='principal' AND e.resource_id=p_target)
    OR (e.event_type='authentication' AND e.principal_id=p_target))
   AND e.event_type IN ('authentication','principal-change','membership-change','role-assignment','resource-read')
   AND e.action IN ('identity.create','identity.update','identity.suspend','identity.reactivate',
    'identity.sessions.revoke','identity.sessions.read','identity.management.enroll','identity.read',
    'identity.activity.read','organization.identity.read','organization.identity.activity.read',
    'membership.read','membership.scopes.read','membership.add','membership.suspend','membership.reactivate','membership.revoke',
    'identity.login','identity.session.create','identity.session.revoke','identity.read-self','identity.disable')
  ORDER BY e.sequence DESC LIMIT 25
 ) safe_events;
 PERFORM set_config('eaag.organization_id',coalesce(old_scope,''),true);
 RETURN result;
 EXCEPTION WHEN OTHERS THEN
  PERFORM set_config('eaag.organization_id',coalesce(old_scope,''),true);
  RAISE;
 END $$;
ALTER FUNCTION audit.iam_p01_activity(text,text,text) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.iam_p01_activity(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.iam_p01_activity(text,text,text) TO eaag_s03_identity,eaag_fp005_management;

-- New closed platform writer. Legacy fp004/fp005 source bytes remain unchanged.
-- Only owning NOLOGIN roots may call this Audit-owned SECURITY DEFINER boundary;
-- runtime/operator roles receive NO direct append or Audit table privilege.
CREATE FUNCTION audit.iam_p01_append_platform(
 p_id text,p_type text,p_occurred timestamptz,p_principal text,p_principal_type text,
 p_action text,p_outcome text,p_reason text,p_request text,p_correlation text,
 p_resolution text,p_resource text,p_kind text,p_revision text,p_previous text,p_digest text)
 RETURNS TABLE(accepted_sequence bigint,accepted_previous_digest text)
  LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE head text; seq bigint; old audit.events%ROWTYPE; expected_type text; expected_kind text; value text;
 BEGIN
  IF current_user<>'eaag_s06_audit_writer'
  OR session_user NOT IN ('eaag_fp005_management','eaag_fp005_operator')
 OR current_setting('transaction_isolation')<>'serializable'
 OR p_reason IS DISTINCT FROM 'iam-p01'
 OR p_resolution IS DISTINCT FROM 'authenticated'
 OR p_principal_type IS DISTINCT FROM 'human-user'
 OR p_principal IS NULL
 OR p_outcome IS NULL OR p_outcome NOT IN ('succeeded','denied')
 OR p_revision IS NOT NULL THEN
  RAISE EXCEPTION 'IAM Audit boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_action IS NULL OR p_action NOT IN (
  'identity.list','identity.read','identity.create','identity.update','identity.suspend',
  'identity.reactivate','identity.sessions.read','identity.sessions.revoke','identity.activity.read',
  'identity.operation.read','identity.management.enroll','identity.subject.admit','organization.identity.list',
  'organization.identity.read','organization.identity.activity.read','membership.manage',
  'workspace.membership.manage','membership.read','membership.scopes.read','membership.add','membership.suspend',
  'membership.reactivate','membership.revoke') THEN
  RAISE EXCEPTION 'IAM Audit action denied' USING ERRCODE='42501';
 END IF;
 IF p_outcome='denied' THEN
  expected_type:='authorization-denied';
  IF p_resource IS NOT NULL OR p_kind IS NOT NULL THEN
   RAISE EXCEPTION 'IAM denial disclosure rejected' USING ERRCODE='23514';
  END IF;
 ELSE
  IF p_action IN ('organization.identity.list','organization.identity.read','organization.identity.activity.read',
    'membership.manage','workspace.membership.manage','membership.read','membership.scopes.read','membership.add',
    'membership.suspend','membership.reactivate','membership.revoke','identity.subject.admit') THEN
   RAISE EXCEPTION 'scoped IAM facts require owning scoped Audit writer' USING ERRCODE='42501';
  END IF;
  expected_type:=CASE WHEN p_action IN ('identity.list','identity.read','identity.sessions.read',
    'identity.activity.read','identity.operation.read') THEN 'resource-read'
   WHEN p_action='identity.management.enroll' THEN 'role-assignment' ELSE 'principal-change' END;
  expected_kind:=CASE WHEN p_action='identity.operation.read' THEN 'operation'
   WHEN p_action='identity.list' THEN 'directory' ELSE 'principal' END;
  IF p_resource IS NULL OR p_kind IS DISTINCT FROM expected_kind THEN
   RAISE EXCEPTION 'IAM Audit target mismatch' USING ERRCODE='23514';
  END IF;
 END IF;
 IF p_type IS DISTINCT FROM expected_type THEN
  RAISE EXCEPTION 'IAM Audit type mismatch' USING ERRCODE='23514';
 END IF;
 FOREACH value IN ARRAY ARRAY[p_id,p_principal,p_action,p_reason,p_request,p_correlation] LOOP
  IF value IS NULL OR value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid IAM Audit identifier' USING ERRCODE='23514';
  END IF;
 END LOOP;
 IF (p_resource IS NOT NULL AND p_resource !~ '^[a-z][a-z0-9._-]{0,127}$')
 OR p_occurred IS NULL OR NOT isfinite(p_occurred)
 OR p_occurred<'0001-01-01 UTC'::timestamptz OR p_occurred>='10000-01-01 UTC'::timestamptz
 OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
 OR (p_previous IS NOT NULL AND p_previous !~ '^[0-9a-f]{64}$') THEN
  RAISE EXCEPTION 'invalid IAM Audit metadata' USING ERRCODE='23514';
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
   RAISE EXCEPTION 'conflicting IAM Audit identity' USING ERRCODE='23505';
  END IF;
  RETURN QUERY SELECT old.sequence,old.previous_digest::text;
  RETURN;
 END IF;
 SELECT state.head_digest::text INTO head FROM audit.fp005_platform_chain_lock() state;
 IF p_previous IS DISTINCT FROM head THEN
  RAISE EXCEPTION 'stale platform Audit head' USING ERRCODE='40001';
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
ALTER FUNCTION audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,
  text,text,text,text,text,text,text,text) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
GRANT EXECUTE ON FUNCTION audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,
 text,text,text,text,text,text,text,text) TO eaag_fp005_execution_owner;

-- Closed authoritative permission facts used as PDP input, NOT a Policy Allow.
CREATE FUNCTION governance.iam_p01_facts(p_digest text,p_org text,p_ws text)
 RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE m record; perms jsonb;
 BEGIN
 IF NOT EXISTS(SELECT 1 FROM identity.context_session(p_digest)) THEN
  RAISE EXCEPTION 'IAM authentication unavailable' USING ERRCODE='42501';
 END IF;
 IF p_org IS NULL THEN
  IF p_ws IS NOT NULL THEN RAISE EXCEPTION 'invalid IAM scope' USING ERRCODE='23514'; END IF;
  SELECT coalesce(jsonb_agg(permission_id ORDER BY permission_id),'[]'::jsonb) INTO perms
   FROM governance.iam_p01_platform_permissions(p_digest);
  RETURN jsonb_build_object('permissions',perms,'memberships',jsonb_build_array(),
   'organizationActive',true,'workspaceActive',true,'membershipsActive',true);
 END IF;
 SELECT * INTO m FROM organization.acc01_membership(p_digest,p_org,p_ws);
 SELECT coalesce(jsonb_agg(action ORDER BY action),'[]'::jsonb) INTO perms FROM
  unnest(ARRAY['membership.manage','organization.identity.list','organization.identity.read',
   'organization.identity.activity.read','workspace.membership.manage']) action
  WHERE governance.iam_p01_has_permission(p_digest,p_org,p_ws,action);
 RETURN jsonb_build_object('permissions',perms,
  'memberships',CASE WHEN m.principal_id IS NULL THEN '[]'::jsonb
   WHEN p_ws IS NULL THEN jsonb_build_array(m.organization_membership_version)
   ELSE jsonb_build_array(m.organization_membership_version,m.workspace_membership_version) END,
  'organizationActive',coalesce(m.organization_status='active',false),
  'workspaceActive',coalesce(m.principal_id IS NOT NULL,false),
  'membershipsActive',coalesce(m.principal_id IS NOT NULL,false));
 END $$;
ALTER FUNCTION governance.iam_p01_facts(text,text,text) OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.iam_p01_facts(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_facts(text,text,text) TO eaag_s03_identity,eaag_fp005_management;

CREATE FUNCTION identity.iam_p01_receipt(p_digest text,p_operation text,p_org text,p_ws text,p_action text)
 RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE actor text; result jsonb;
 BEGIN
 SELECT s.principal_id INTO actor FROM identity.context_session(p_digest) s;
 IF actor IS NULL OR NOT governance.iam_p01_has_permission(p_digest,p_org,p_ws,p_action) THEN
  RAISE EXCEPTION 'IAM receipt unavailable' USING ERRCODE='42501';
 END IF;
 SELECT r.receipt INTO result FROM identity.iam_operation_receipts r
 WHERE r.actor_id=actor AND r.operation_id=p_operation
  AND r.receipt->'scope'=CASE WHEN p_org IS NULL THEN jsonb_build_object('type','platform')
   WHEN p_ws IS NULL THEN jsonb_build_object('type','organization','organizationId',p_org)
   ELSE jsonb_build_object('type','workspace','organizationId',p_org,'workspaceId',p_ws) END;
 RETURN result;
 END $$;
ALTER FUNCTION identity.iam_p01_receipt(text,text,text,text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.iam_p01_receipt(text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.iam_p01_receipt(text,text,text,text,text) TO eaag_s03_identity,eaag_fp005_management;

-- Offline operator admission binds an exact subject/tenant to the acting admin.
-- It conveys no directory, membership, role, content or HTTP execution grant.
CREATE TABLE governance.iam_p01_admissions (
 actor_id varchar(128) NOT NULL REFERENCES identity.principals,
 organization_id varchar(128) NOT NULL REFERENCES organization.organizations,
 subject_id varchar(128) NOT NULL REFERENCES identity.principals,
 operator_id varchar(128) NOT NULL REFERENCES identity.principals,
 version bigint NOT NULL CHECK(version>0),
 consumed boolean NOT NULL DEFAULT false,
 PRIMARY KEY(actor_id,organization_id,subject_id),
 CHECK(operator_id<>actor_id)
);
ALTER TABLE governance.iam_p01_admissions OWNER TO eaag_s02_owner;
REVOKE ALL ON governance.iam_p01_admissions FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;

-- Serialize the same complete required permission set on one eligible subject;
-- no simple administrator count and no merging partial coverage across people.
CREATE FUNCTION governance.iam_p01_assert_coverage(p_org text)
 RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE required jsonb; old_scope text;
 BEGIN
 old_scope:=current_setting('eaag.organization_id',true);
 PERFORM set_config('eaag.organization_id',p_org,true);
 PERFORM pg_advisory_xact_lock(hashtextextended(p_org,404));
 SELECT c.permissions INTO required FROM governance.administrative_coverage c
 WHERE c.organization_id=p_org AND c.coordinated;
 IF required IS NOT NULL AND NOT EXISTS(
  SELECT 1 FROM organization.organization_memberships m
  CROSS JOIN LATERAL identity.principal_eligibility(m.principal_id) p
  WHERE m.organization_id=p_org AND m.status='active' AND p.status='active'
   AND p.principal_type='human-user'
   AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements_text(required) need(permission_id)
    WHERE NOT EXISTS(SELECT 1 FROM governance.assignments a
     JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
     JOIN governance.role_permissions rp ON rp.organization_id=r.organization_id AND rp.role_id=r.role_id
     WHERE a.organization_id=p_org AND a.principal_id=m.principal_id AND a.principal_type=p.principal_type
      AND a.status='active' AND a.scope_type='organization' AND a.workspace_id IS NULL
      AND r.scope_type='organization' AND r.workspace_id IS NULL
      AND rp.permission_id=need.permission_id AND rp.scope_type='organization'))
 ) THEN RAISE EXCEPTION 'required administrative coverage unavailable' USING ERRCODE='23514'; END IF;
 PERFORM set_config('eaag.organization_id',coalesce(old_scope,''),true);
 EXCEPTION WHEN OTHERS THEN
  PERFORM set_config('eaag.organization_id',coalesce(old_scope,''),true); RAISE;
 END $$;
ALTER FUNCTION governance.iam_p01_assert_coverage(text) OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.iam_p01_assert_coverage(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_assert_coverage(text) TO eaag_fp005_execution_owner;

-- Scoped canonical append shares the Organization chain with established Audit.
-- Root locks and SERIALIZABLE prevent a stale prefix from being acknowledged.
CREATE FUNCTION audit.iam_p01_append_scoped(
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
 IF p_ws IS NOT NULL AND NOT EXISTS(SELECT 1 FROM organization.workspaces
  WHERE organization_id=p_org AND workspace_id=p_ws) THEN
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
 IF audit.integrity_status(p_org) IS DISTINCT FROM 'clear' THEN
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
REVOKE ALL ON FUNCTION audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
GRANT EXECUTE ON FUNCTION audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)
 TO eaag_fp005_execution_owner;

-- Actor/scope/action-bound receipt insertion, callable ONLY by the closed root.
-- The public runtime cannot SELECT/INSERT the ledger or call this participant.
CREATE FUNCTION identity.iam_p01_record_receipt(p_digest text,p_receipt jsonb,p_permission text)
 RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE actor text; selected jsonb; org text; ws text;
 BEGIN
 IF session_user<>'eaag_fp005_management'
 OR current_setting('transaction_isolation')<>'serializable'
 OR p_receipt IS NULL OR jsonb_typeof(p_receipt)<>'object' THEN
  RAISE EXCEPTION 'IAM receipt participant denied' USING ERRCODE='42501';
 END IF;
 SELECT s.principal_id INTO actor FROM identity.context_session(p_digest) s;
 selected:=p_receipt->'scope'; org:=selected->>'organizationId'; ws:=selected->>'workspaceId';
 IF actor IS NULL OR selected IS DISTINCT FROM
   (CASE WHEN org IS NULL THEN jsonb_build_object('type','platform')
   WHEN ws IS NULL THEN jsonb_build_object('type','organization','organizationId',org)
    ELSE jsonb_build_object('type','workspace','organizationId',org,'workspaceId',ws) END)
  OR p_permission IS DISTINCT FROM (CASE
  WHEN p_receipt->>'action' LIKE 'membership.%' THEN
   CASE WHEN ws IS NULL THEN 'membership.manage' ELSE 'workspace.membership.manage' END
   ELSE p_receipt->>'action' END)
 OR NOT governance.iam_p01_has_permission(p_digest,org,ws,p_permission) THEN
  RAISE EXCEPTION 'IAM receipt binding denied' USING ERRCODE='42501';
 END IF;
 INSERT INTO identity.iam_operation_receipts(actor_id,operation_id,receipt)
 VALUES(actor,p_receipt->>'operationId',p_receipt);
 END $$;
ALTER FUNCTION identity.iam_p01_record_receipt(text,jsonb,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.iam_p01_record_receipt(text,jsonb,text)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
GRANT EXECUTE ON FUNCTION identity.iam_p01_record_receipt(text,jsonb,text) TO eaag_fp005_execution_owner;

-- Identity owns lifecycle mutation and revocation. This participant never
-- commits, records a partial receipt, or grants its owner role to the runtime.
GRANT EXECUTE ON FUNCTION identity.context_session(text),
 governance.iam_p01_has_permission(text,text,text,text)
 TO eaag_s041_identity_cap;
CREATE FUNCTION identity.iam_p01_lifecycle(
 p_digest text,p_target text,p_action text,p_expected bigint)
 RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE actor text; current_status text; actual_version bigint;
 BEGIN
 IF session_user<>'eaag_fp005_management'
 OR current_setting('transaction_isolation')<>'serializable'
 OR p_action IS NULL OR p_action NOT IN ('identity.suspend','identity.reactivate')
 OR p_expected IS NULL OR p_expected<1 THEN
  RAISE EXCEPTION 'IAM lifecycle root denied' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 SELECT principal_id INTO actor FROM identity.context_session(p_digest);
 IF actor IS NULL OR actor=p_target
 OR NOT governance.iam_p01_has_permission(p_digest,NULL,NULL,p_action) THEN
  RAISE EXCEPTION 'IAM lifecycle authority denied' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_target,405));
 PERFORM governance.lock_subject_organizations(p_target);
 SELECT status,version INTO current_status,actual_version FROM identity.principals
 WHERE principal_id=p_target AND principal_type='human-user' FOR UPDATE;
 IF actual_version IS NULL OR actual_version<>p_expected THEN
  RAISE EXCEPTION 'IAM identity revision conflict' USING ERRCODE='40001';
 END IF;
 IF (p_action='identity.suspend' AND current_status<>'active')
 OR (p_action='identity.reactivate' AND current_status<>'disabled') THEN
  RAISE EXCEPTION 'invalid IAM lifecycle transition' USING ERRCODE='23514';
 END IF;
 UPDATE identity.principals SET status=CASE WHEN p_action='identity.suspend' THEN 'disabled' ELSE 'active' END,
  version=version+1 WHERE principal_id=p_target AND version=p_expected;
 -- Revocation is monotonic. Reactivation never resurrects an old session.
 IF p_action='identity.suspend' THEN
  UPDATE identity.sessions SET revoked=true WHERE principal_id=p_target;
 END IF;
 PERFORM governance.assert_subject_continuity(p_target);
 RETURN p_expected+1;
 END $$;
ALTER FUNCTION identity.iam_p01_lifecycle(text,text,text,bigint) OWNER TO eaag_s041_identity_cap;
REVOKE ALL ON FUNCTION identity.iam_p01_lifecycle(text,text,text,bigint)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
GRANT EXECUTE ON FUNCTION identity.iam_p01_lifecycle(text,text,text,bigint) TO eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION audit.integrity_status(text) TO eaag_fp005_execution_owner,eaag_s02_owner;
GRANT EXECUTE ON FUNCTION governance.iam_p01_assert_coverage(text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION identity.iam_p01_lifecycle(text,text,text,bigint) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION identity.iam_p01_receipt(text,text,text,text,text) TO eaag_s02_owner;
-- Root also runs as the secdef owner; only root helpers can reach this table.
GRANT EXECUTE ON FUNCTION identity.iam_p01_record_receipt(text,jsonb,text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text) TO eaag_s02_owner;

-- H06: reuse owning NOLOGIN capabilities and their existing FORCE-RLS policies.
-- No new policy, role membership, runtime table grant or BYPASSRLS is introduced.
CREATE FUNCTION organization.iam_p01_organization_active(p_org text)
 RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT 1 FROM organization.organizations o
  WHERE o.organization_id=p_org AND o.status='active')
 $$;
ALTER FUNCTION organization.iam_p01_organization_active(text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.iam_p01_organization_active(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.iam_p01_organization_active(text) TO eaag_s02_owner;

CREATE FUNCTION organization.iam_p01_subject_organizations(
 p_digest text,p_target text,p_action text)
 RETURNS TABLE(organization_id varchar)
 LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 BEGIN
 IF p_action IS NULL OR p_action NOT IN ('identity.suspend','identity.reactivate')
 OR NOT governance.iam_p01_has_permission(p_digest,NULL,NULL,p_action) THEN
  RAISE EXCEPTION 'IAM continuity projection denied' USING ERRCODE='42501';
 END IF;
 RETURN QUERY SELECT m.organization_id FROM organization.organization_memberships m
  WHERE m.principal_id=p_target ORDER BY m.organization_id;
 END $$;
ALTER FUNCTION organization.iam_p01_subject_organizations(text,text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.iam_p01_subject_organizations(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.iam_p01_subject_organizations(text,text,text) TO eaag_s02_owner;

CREATE FUNCTION audit.iam_p01_scoped_head(p_org text)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE head text;
 BEGIN
 IF session_user NOT IN ('eaag_fp005_management','eaag_fp005_operator')
 OR current_setting('transaction_isolation')<>'serializable'
 OR p_org IS NULL OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$'
 OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org THEN
  RAISE EXCEPTION 'IAM scoped head denied' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_org,6061));
 SELECT e.integrity_digest INTO head FROM audit.events e
  WHERE e.organization_id=p_org ORDER BY e.sequence DESC LIMIT 1;
 RETURN head;
 END $$;
ALTER FUNCTION audit.iam_p01_scoped_head(text) OWNER TO eaag_s06_audit_writer;
REVOKE ALL ON FUNCTION audit.iam_p01_scoped_head(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION audit.iam_p01_scoped_head(text) TO eaag_s02_owner;

GRANT USAGE ON SCHEMA identity,organization,governance TO eaag_s06_audit_writer;
GRANT EXECUTE ON FUNCTION governance.iam_p01_has_permission(text,text,text,text),
 organization.iam_p01_member(text,text,text,text,text),audit.integrity_status(text)
 TO eaag_s06_audit_writer;

CREATE OR REPLACE FUNCTION governance.iam_p01_has_permission(
 p_digest text,p_org text,p_ws text,p_action text)
 RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 BEGIN
 IF p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$' OR p_action IS NULL THEN RETURN false; END IF;
 IF p_org IS NULL THEN
  IF p_ws IS NOT NULL THEN RETURN false; END IF;
  RETURN EXISTS(SELECT 1 FROM governance.iam_p01_platform_permissions(p_digest) p
   WHERE p.permission_id=p_action);
 END IF;
 IF p_action NOT IN ('membership.manage','organization.identity.list',
  'organization.identity.read','organization.identity.activity.read',
  'workspace.membership.manage','workspace.read')
 OR NOT EXISTS(SELECT 1 FROM organization.acc01_membership(p_digest,p_org,p_ws) m
  WHERE m.organization_status='active') THEN RETURN false; END IF;
 IF p_ws IS NULL THEN
  RETURN p_action<>'workspace.membership.manage' AND p_action<>'workspace.read' AND EXISTS(
   SELECT 1 FROM governance.acc01_roles(p_digest,p_org,NULL) r
   CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
   WHERE p->>'id'=p_action AND p->>'scope'='organization');
 END IF;
 RETURN p_action IN ('workspace.membership.manage','workspace.read') AND EXISTS(
  SELECT 1 FROM governance.acc01_workspace_roles(p_digest,p_org,p_ws) r
  CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
  WHERE p->>'id'=p_action AND p->>'scope'='workspace');
 END $$;

CREATE OR REPLACE FUNCTION identity.iam_p01_authenticate(p_digest text)
 RETURNS TABLE(actor_id varchar,display_name varchar,account_status varchar,account_version bigint,
  locale varchar,business_timezone varchar,session_id varchar,session_issuer varchar,
  authenticated_at timestamptz,expires_at timestamptz,idle_expires_at timestamptz)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.principal_id,p.display_name,p.status,p.version,p.locale,p.business_timezone,
  s.session_id,s.issuer,s.issued_at,s.expires_at,s.idle_expires_at
 FROM identity.sessions s JOIN identity.principals p ON p.principal_id=s.principal_id
 JOIN identity.credentials c ON c.principal_id=p.principal_id
 WHERE p_digest ~ '^[0-9a-f]{64}$' AND s.digest=p_digest AND NOT s.revoked AND NOT c.revoked
  AND p.status='active' AND p.principal_type='human-user' AND s.credential_version=c.version
  AND s.audience='eaag-isolated' AND s.issuer='eaag-local-isolated'
  AND s.issued_at<=transaction_timestamp() AND s.expires_at>transaction_timestamp()
  AND s.idle_expires_at>transaction_timestamp()
 $$;
ALTER FUNCTION identity.iam_p01_authenticate(text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.iam_p01_authenticate(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.iam_p01_authenticate(text) TO eaag_fp005_management,eaag_s03_identity;

CREATE FUNCTION organization.iam_p01_workspace_effective(p_org text,p_ws text)
 RETURNS boolean LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE ok boolean;
 BEGIN
 IF p_org IS NULL OR p_ws IS NULL THEN RETURN false; END IF;
 IF NOT EXISTS(SELECT 1 FROM organization.organizations WHERE organization_id=p_org AND status='active') THEN RETURN false; END IF;
  WITH RECURSIVE chain(ws,parent,status,depth,path) AS (
   SELECT workspace_id,parent_workspace_id,status,1,ARRAY[workspace_id]::varchar[]
   FROM organization.workspaces WHERE organization_id=p_org AND workspace_id=p_ws
  UNION ALL
   SELECT w.workspace_id,w.parent_workspace_id,w.status,chain.depth+1,chain.path||w.workspace_id
   FROM chain JOIN organization.workspaces w
    ON w.organization_id=p_org AND w.workspace_id=chain.parent
   WHERE chain.depth<8 AND NOT (w.workspace_id=ANY(chain.path))
 )
  SELECT coalesce(count(*) BETWEEN 1 AND 8 AND bool_and(status='active')
   AND bool_or(parent IS NULL),false) INTO ok FROM chain;
 RETURN coalesce(ok,false);
 END $$;
ALTER FUNCTION organization.iam_p01_workspace_effective(text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.iam_p01_workspace_effective(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.iam_p01_workspace_effective(text,text) TO eaag_s02_owner;

CREATE FUNCTION governance.iam_p01_require(p_digest text,p_org text,p_ws text,p_action text)
 RETURNS void LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 BEGIN
 IF NOT governance.iam_p01_has_permission(p_digest,p_org,p_ws,p_action) THEN
  RAISE EXCEPTION 'IAM operation unavailable' USING ERRCODE='42501';
 END IF;
 END $$;
ALTER FUNCTION governance.iam_p01_require(text,text,text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_require(text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_require(text,text,text,text) TO eaag_fp005_management,eaag_s02_owner;
GRANT EXECUTE ON FUNCTION identity.iam_p01_authenticate(text),
 governance.iam_p01_require(text,text,text,text)
 TO eaag_s051_organization_read;

CREATE FUNCTION identity.iam_p01_directory(p_digest text,p_org text,p_query jsonb)
  RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog
  SET eaag.organization_id='' AS $$
 DECLARE actor text; search text; id_status text; member_status text; sort_key text;
 descending boolean; off integer; lim integer; result jsonb;
 BEGIN
 SELECT actor_id INTO actor FROM identity.iam_p01_authenticate(p_digest);
 IF actor IS NULL OR p_query IS NULL OR jsonb_typeof(p_query)<>'object'
  OR p_query - ARRAY['search','identityStatus','membershipStatus','sort','descending','offset','limit'] <> '{}'::jsonb
  OR p_query->>'sort' NOT IN ('principalId','displayName','identityStatus')
  OR p_query->>'descending' NOT IN ('true','false')
  OR (p_query->>'offset')::integer NOT BETWEEN 0 AND 10000
  OR (p_query->>'limit')::integer NOT BETWEEN 1 AND 25
  OR length(coalesce(p_query->>'search',''))>128
  OR coalesce(p_query->>'search','') ~ '[\x01-\x1f\x7f]'
  OR (p_query->>'identityStatus') IS NOT NULL AND p_query->>'identityStatus' NOT IN ('active','disabled')
  OR (p_org IS NULL AND (p_query->>'membershipStatus') IS NOT NULL)
  OR (p_org IS NOT NULL AND (p_query->>'membershipStatus') IS NOT NULL
   AND p_query->>'membershipStatus' NOT IN ('active','suspended','revoked')) THEN
  RAISE EXCEPTION 'invalid identity directory query' USING ERRCODE='23514';
 END IF;
 IF NOT governance.iam_p01_has_permission(p_digest,p_org,NULL,
  CASE WHEN p_org IS NULL THEN 'identity.list' ELSE 'organization.identity.list' END) THEN
  RAISE EXCEPTION 'identity directory unavailable' USING ERRCODE='42501';
 END IF;
  PERFORM set_config('eaag.organization_id',coalesce(p_org,''),true);
  search:=lower(coalesce(p_query->>'search','')); id_status:=p_query->>'identityStatus';
 member_status:=p_query->>'membershipStatus'; sort_key:=p_query->>'sort';
 descending:=(p_query->>'descending')::boolean;
 off:=(p_query->>'offset')::integer; lim:=(p_query->>'limit')::integer;
 WITH scoped AS MATERIALIZED (
  SELECT p.principal_id,p.display_name,p.status,p.version,
   CASE WHEN p_org IS NULL THEN NULL ELSE m.status END membership_status,
   CASE WHEN p_org IS NULL THEN NULL ELSE m.version END membership_version
  FROM identity.principals p
  LEFT JOIN organization.organization_memberships m
   ON m.principal_id=p.principal_id AND m.organization_id=p_org
  WHERE p.principal_type='human-user'
   AND (p_org IS NULL OR m.principal_id IS NOT NULL)
   AND (id_status IS NULL OR p.status=id_status)
   AND (member_status IS NULL OR m.status=member_status)
 ), matches AS MATERIALIZED (
  SELECT *, CASE sort_key WHEN 'principalId' THEN principal_id
   WHEN 'displayName' THEN lower(display_name COLLATE "C") ELSE status END sort_value
  FROM scoped
  WHERE search='' OR position(search in lower(principal_id COLLATE "C"))>0
   OR position(search in lower(display_name COLLATE "C"))>0
 ), page AS (
  SELECT * FROM matches ORDER BY
   CASE WHEN descending THEN sort_value END DESC NULLS LAST,
   CASE WHEN NOT descending THEN sort_value END ASC NULLS LAST,
   CASE WHEN descending THEN principal_id COLLATE "C" END DESC NULLS LAST,
   CASE WHEN NOT descending THEN principal_id COLLATE "C" END ASC NULLS LAST
  LIMIT lim OFFSET off
 )
 SELECT jsonb_build_object(
  'items',coalesce((SELECT jsonb_agg(jsonb_build_object(
   'principalId',principal_id,'displayName',display_name,'identityStatus',status,
   'version',version,'membershipStatus',membership_status,'membershipVersion',membership_version)
   ORDER BY CASE WHEN descending THEN sort_value END DESC NULLS LAST,
    CASE WHEN NOT descending THEN sort_value END ASC NULLS LAST,
    CASE WHEN descending THEN principal_id COLLATE "C" END DESC NULLS LAST,
    CASE WHEN NOT descending THEN principal_id COLLATE "C" END ASC NULLS LAST) FROM page),'[]'::jsonb),
  'total',(SELECT count(*) FROM matches)) INTO result;
 RETURN result;
 END $$;
ALTER FUNCTION identity.iam_p01_directory(text,text,jsonb) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.iam_p01_directory(text,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.iam_p01_directory(text,text,jsonb) TO eaag_fp005_management,eaag_s02_owner;

CREATE FUNCTION identity.iam_p01_read(p_digest text,p_org text,p_ws text,p_target text,p_kind text)
  RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog
  SET eaag.organization_id='' AS $$
  DECLARE actor text; account record; member record; action_name text; items jsonb; result jsonb;
   member_status text; member_version bigint;
 BEGIN
 SELECT actor_id INTO actor FROM identity.iam_p01_authenticate(p_digest);
 IF actor IS NULL OR p_target IS NULL OR p_target !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_kind IS NULL OR p_kind NOT IN ('identity.read','membership.read','identity.sessions.read','identity.activity.read') THEN
  RAISE EXCEPTION 'invalid identity read' USING ERRCODE='23514';
 END IF;
  PERFORM set_config('eaag.organization_id',coalesce(p_org,''),true);
  SELECT principal_id,display_name,status,version,locale,business_timezone
  INTO account FROM identity.principals WHERE principal_id=p_target AND principal_type='human-user';
   IF NOT FOUND THEN RAISE EXCEPTION 'identity unavailable' USING ERRCODE='42501'; END IF;
 IF p_kind='identity.sessions.read' THEN
  IF p_org IS NOT NULL OR p_ws IS NOT NULL THEN RAISE EXCEPTION 'identity sessions require platform scope' USING ERRCODE='23514'; END IF;
  PERFORM governance.iam_p01_require(p_digest,NULL,NULL,'identity.sessions.read');
  SELECT coalesce(jsonb_agg(jsonb_build_object(
   'sessionId',s.session_id,'issuedAt',s.issued_at,'expiresAt',s.expires_at,
   'idleExpiresAt',s.idle_expires_at,'revoked',s.revoked,'version',CASE WHEN s.revoked THEN 2 ELSE 1 END,
   'live',NOT s.revoked AND NOT c.revoked AND account.status='active'
    AND s.credential_version=c.version AND s.issued_at<=transaction_timestamp()
    AND s.expires_at>transaction_timestamp() AND s.idle_expires_at>transaction_timestamp())
   ORDER BY s.session_id),'[]'::jsonb) INTO items
  FROM identity.sessions s LEFT JOIN identity.credentials c ON c.principal_id=s.principal_id
  WHERE s.principal_id=p_target;
  RETURN jsonb_build_object('items',items);
 END IF;
 IF p_kind='identity.activity.read' THEN
  IF p_ws IS NOT NULL THEN RAISE EXCEPTION 'invalid activity scope' USING ERRCODE='23514'; END IF;
  IF p_org IS NULL THEN
   PERFORM governance.iam_p01_require(p_digest,NULL,NULL,'identity.activity.read');
  ELSE
   PERFORM governance.iam_p01_require(p_digest,p_org,NULL,'organization.identity.activity.read');
  END IF;
  RETURN audit.iam_p01_activity(p_digest,p_org,p_target);
 END IF;
 IF p_kind='membership.read' THEN
  IF p_org IS NULL THEN RAISE EXCEPTION 'membership scope required' USING ERRCODE='23514'; END IF;
  IF p_ws IS NULL THEN
   PERFORM governance.iam_p01_require(p_digest,p_org,NULL,'membership.manage');
  ELSE
   PERFORM governance.iam_p01_require(p_digest,p_org,p_ws,'workspace.membership.manage');
  END IF;
  SELECT organization_id,principal_id,status,version INTO member
   FROM organization.organization_memberships WHERE organization_id=p_org AND principal_id=p_target;
  IF NOT FOUND THEN RAISE EXCEPTION 'membership unavailable' USING ERRCODE='42501'; END IF;
  items:=jsonb_build_array(jsonb_build_object(
   'scope',jsonb_build_object('type','organization','organizationId',p_org),
   'status',member.status,'version',member.version));
  IF p_ws IS NULL OR governance.iam_p01_has_permission(p_digest,p_org,p_ws,'workspace.membership.manage') THEN
   items:=items||coalesce((SELECT jsonb_agg(jsonb_build_object(
    'scope',jsonb_build_object('type','workspace','organizationId',w.organization_id,'workspaceId',w.workspace_id),
    'status',w.status,'version',w.version,
    'effectiveEligible',w.status='active' AND member.status='active' AND account.status='active'
     AND organization.iam_p01_workspace_effective(p_org,w.workspace_id))
    ORDER BY w.workspace_id)
   FROM organization.workspace_memberships w
   WHERE w.organization_id=p_org AND w.principal_id=p_target
    AND (p_ws IS NULL OR w.workspace_id=p_ws)
    AND governance.iam_p01_has_permission(p_digest,p_org,w.workspace_id,'workspace.membership.manage')),'[]'::jsonb);
  END IF;
  RETURN jsonb_build_object('items',items);
 END IF;
 IF p_ws IS NOT NULL THEN RAISE EXCEPTION 'invalid identity detail scope' USING ERRCODE='23514'; END IF;
 IF p_org IS NULL THEN
  PERFORM governance.iam_p01_require(p_digest,NULL,NULL,'identity.read');
 ELSE
  PERFORM governance.iam_p01_require(p_digest,p_org,NULL,'organization.identity.read');
   SELECT organization_id,principal_id,status,version INTO member
    FROM organization.organization_memberships WHERE organization_id=p_org AND principal_id=p_target;
   IF NOT FOUND THEN RAISE EXCEPTION 'identity unavailable' USING ERRCODE='42501'; END IF;
   member_status:=member.status; member_version:=member.version;
 END IF;
 RETURN jsonb_build_object(
  'principalId',account.principal_id,'displayName',account.display_name,
  'identityStatus',account.status,'version',account.version,
   'membershipStatus',member_status,
   'membershipVersion',member_version,
  'scope',CASE WHEN p_org IS NULL THEN jsonb_build_object('type','platform')
   ELSE jsonb_build_object('type','organization','organizationId',p_org) END,
  'preferences',jsonb_build_object('locale',account.locale,'timezone',account.business_timezone));
 END $$;
ALTER FUNCTION identity.iam_p01_read(text,text,text,text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.iam_p01_read(text,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.iam_p01_read(text,text,text,text,text) TO eaag_fp005_management,eaag_s02_owner;

CREATE FUNCTION organization.iam_p01_eligible_scopes(p_digest text,p_org text,p_target text,p_search text,p_offset integer,p_limit integer)
 RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE actor text; total integer; rows jsonb;
 BEGIN
 SELECT actor_id INTO actor FROM identity.iam_p01_authenticate(p_digest);
 IF actor IS NULL OR p_org IS NULL OR p_target IS NULL OR p_target !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_search IS NULL OR length(p_search)>128 OR p_search ~ '[\x01-\x1f\x7f]'
  OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000
  OR p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 25 THEN
  RAISE EXCEPTION 'invalid membership scope query' USING ERRCODE='23514';
 END IF;
 PERFORM governance.iam_p01_require(p_digest,p_org,NULL,'membership.manage');
  IF NOT EXISTS(SELECT 1 FROM identity.acc01_active_human_summary(p_target) p
   JOIN organization.organization_memberships m
  ON m.principal_id=p.principal_id AND m.organization_id=p_org
   WHERE p.principal_id=p_target AND m.status='active') THEN
  RAISE EXCEPTION 'eligible subject unavailable' USING ERRCODE='42501';
 END IF;
 WITH eligible AS MATERIALIZED (
  SELECT w.workspace_id,
   CASE WHEN governance.iam_p01_has_permission(p_digest,p_org,w.workspace_id,'workspace.read')
    THEN w.name ELSE w.workspace_id END label
  FROM organization.workspaces w
  WHERE w.organization_id=p_org
   AND organization.iam_p01_workspace_effective(p_org,w.workspace_id)
   AND governance.iam_p01_has_permission(p_digest,p_org,w.workspace_id,'workspace.membership.manage')
 ), matches AS MATERIALIZED (
  SELECT * FROM eligible WHERE position(lower(p_search COLLATE "C") in lower(workspace_id||E'\n'||label COLLATE "C"))>0
 ), page AS (
  SELECT * FROM matches ORDER BY workspace_id COLLATE "C" OFFSET p_offset LIMIT p_limit
 )
 SELECT (SELECT count(*) FROM matches),
  coalesce((SELECT jsonb_agg(jsonb_build_object(
   'scope',jsonb_build_object('type','workspace','organizationId',p_org,'workspaceId',workspace_id),
   'label',label) ORDER BY workspace_id COLLATE "C") FROM page),'[]'::jsonb)
 INTO total,rows;
 RETURN jsonb_build_object('items',rows,'total',total,'offset',p_offset,'limit',p_limit);
 END $$;
ALTER FUNCTION organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer) TO eaag_fp005_management,eaag_s02_owner;

CREATE FUNCTION governance.iam_p01_emit_audit(p_digest text,p_audit jsonb)
  RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog
  SET eaag.organization_id='' AS $$
 DECLARE actor text; scope jsonb; kind_scope text; org text; ws text; previous text; accepted record;
 BEGIN
 SELECT actor_id INTO actor FROM identity.iam_p01_authenticate(p_digest);
 IF actor IS NULL OR p_audit IS NULL OR jsonb_typeof(p_audit)<>'object'
  OR p_audit - ARRAY['id','type','occurred','action','outcome','request','resource','kind','digest','scope','principal'] <> '{}'::jsonb
  OR p_audit->>'principal' IS DISTINCT FROM actor
  OR p_audit->>'digest' !~ '^[0-9a-f]{64}$'
  OR p_audit->>'action' IS NULL OR p_audit->>'action' !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_audit->>'id' IS NULL OR p_audit->>'id' !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_audit->>'request' IS NULL OR p_audit->>'request' !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_audit->>'occurred' IS NULL OR p_audit->>'outcome' NOT IN ('succeeded','denied') THEN
  RAISE EXCEPTION 'invalid IAM Audit submission' USING ERRCODE='23514';
 END IF;
 scope:=p_audit->'scope';
 IF scope IS NULL OR jsonb_typeof(scope)<>'object' OR scope->>'type' NOT IN ('platform','organization','workspace') THEN
  RAISE EXCEPTION 'invalid IAM Audit scope' USING ERRCODE='23514';
 END IF;
 kind_scope:=scope->>'type'; org:=scope->>'organizationId'; ws:=scope->>'workspaceId';
 IF kind_scope='platform' THEN
  IF scope <> jsonb_build_object('type','platform') THEN RAISE EXCEPTION 'invalid platform Audit scope' USING ERRCODE='23514'; END IF;
   SELECT h.head_digest INTO previous FROM audit.fp005_platform_chain_lock() h;
  SELECT * INTO accepted FROM audit.iam_p01_append_platform(
   p_audit->>'id',p_audit->>'type',(p_audit->>'occurred')::timestamptz,actor,'human-user',
   p_audit->>'action',p_audit->>'outcome','iam-p01',p_audit->>'request',p_audit->>'request',
   'authenticated',p_audit->>'resource',p_audit->>'kind',NULL,previous,p_audit->>'digest');
 ELSE
  IF org IS NULL OR org !~ '^[a-z][a-z0-9._-]{0,127}$'
   OR (kind_scope='organization' AND ws IS NOT NULL)
   OR (kind_scope='workspace' AND (ws IS NULL OR ws !~ '^[a-z][a-z0-9._-]{0,127}$')) THEN
   RAISE EXCEPTION 'invalid scoped IAM Audit' USING ERRCODE='23514';
  END IF;
   PERFORM set_config('eaag.organization_id',org,true);
   previous:=audit.iam_p01_scoped_head(org);
  SELECT * INTO accepted FROM audit.iam_p01_append_scoped(
   p_audit->>'id',p_audit->>'type',(p_audit->>'occurred')::timestamptz,actor,
   p_audit->>'action',org,ws,p_audit->>'resource',p_audit->>'kind',p_audit->>'request',
   p_audit->>'digest',previous);
 END IF;
 END $$;
ALTER FUNCTION governance.iam_p01_emit_audit(text,jsonb) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_emit_audit(text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_emit_audit(text,jsonb) TO eaag_fp005_management,eaag_s02_owner;

CREATE FUNCTION governance.iam_p01_execute(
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
    OR p_command->'preferences' - ARRAY['locale','timezone'] <> '{}'::jsonb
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
ALTER FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text) TO eaag_fp005_management,eaag_s02_owner;

-- Offline operator authority enrollment: only the distinct trusted operator
-- role may invoke; no bootstrap grant, wildcard or self-enrollment.
CREATE FUNCTION governance.iam_p01_enroll_platform(
 p_operator text,p_subject text,p_assignment_id text,p_event_id text,p_occurred timestamptz,p_digest text)
 RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE op_status text; subject_status text; previous text; accepted record;
 BEGIN
 IF session_user<>'eaag_fp005_operator'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operator IS NULL OR p_subject IS NULL OR p_assignment_id IS NULL OR p_event_id IS NULL
  OR p_operator !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_subject !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_assignment_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_event_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_occurred IS NULL OR NOT isfinite(p_occurred)
  OR p_digest !~ '^[0-9a-f]{64}$'
  OR p_operator=p_subject THEN
  RAISE EXCEPTION 'IAM enrollment boundary denied' USING ERRCODE='42501';
 END IF;
 SELECT status INTO op_status FROM identity.principals
  WHERE principal_id=p_operator AND principal_type='human-user' FOR SHARE;
 SELECT status INTO subject_status FROM identity.principals
  WHERE principal_id=p_subject AND principal_type='human-user' FOR UPDATE;
 IF op_status IS DISTINCT FROM 'active' OR subject_status IS DISTINCT FROM 'active' THEN
  RAISE EXCEPTION 'eligible IAM enrollment subjects required' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 IF EXISTS(SELECT 1 FROM governance.iam_p01_platform_authorities WHERE principal_id=p_subject)
  OR EXISTS(SELECT 1 FROM governance.iam_p01_platform_authorities WHERE assignment_id=p_assignment_id) THEN
  RAISE EXCEPTION 'IAM authority already enrolled' USING ERRCODE='23505';
 END IF;
 INSERT INTO governance.iam_p01_platform_authorities(assignment_id,principal_id,operator_id,status,version)
 VALUES(p_assignment_id,p_subject,p_operator,'active',1);
  SELECT h.head_digest INTO previous FROM audit.fp005_platform_chain_lock() h;
 SELECT * INTO accepted FROM audit.iam_p01_append_platform(
  p_event_id,'role-assignment',p_occurred,p_operator,'human-user','identity.management.enroll',
  'succeeded','iam-p01',p_event_id,p_event_id,'authenticated',p_subject,'principal',NULL,previous,p_digest);
 END $$;
ALTER FUNCTION governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)
 TO eaag_fp005_operator;

CREATE FUNCTION governance.iam_p01_admit_subject(
 p_operator text,p_actor text,p_org text,p_subject text,
 p_event_id text,p_occurred timestamptz,p_digest text)
  RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog
  SET eaag.organization_id='' AS $$
  DECLARE op_status text; actor_status text; subject_status text; org_active boolean;
  previous text; accepted record;
 BEGIN
 IF session_user<>'eaag_fp005_operator'
  OR current_setting('transaction_isolation')<>'serializable'
  OR p_operator IS NULL OR p_actor IS NULL OR p_org IS NULL OR p_subject IS NULL
  OR p_event_id IS NULL OR p_event_id !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_occurred IS NULL OR NOT isfinite(p_occurred)
  OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
  OR p_operator !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_actor !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_org !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_subject !~ '^[a-z][a-z0-9._-]{0,127}$'
  OR p_operator=p_actor OR p_operator=p_subject OR p_actor=p_subject THEN
  RAISE EXCEPTION 'IAM subject admission denied' USING ERRCODE='42501';
 END IF;
 SELECT status INTO op_status FROM identity.principals WHERE principal_id=p_operator AND principal_type='human-user' FOR SHARE;
 SELECT status INTO actor_status FROM identity.principals WHERE principal_id=p_actor AND principal_type='human-user' FOR SHARE;
 SELECT status INTO subject_status FROM identity.principals WHERE principal_id=p_subject AND principal_type='human-user' FOR SHARE;
  org_active:=organization.iam_p01_organization_active(p_org);
 IF op_status IS DISTINCT FROM 'active' OR actor_status IS DISTINCT FROM 'active'
   OR subject_status IS DISTINCT FROM 'active' OR org_active IS DISTINCT FROM true THEN
  RAISE EXCEPTION 'eligible IAM admission subjects required' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(310016);
 INSERT INTO governance.iam_p01_admissions(actor_id,organization_id,subject_id,operator_id,version,consumed)
 VALUES(p_actor,p_org,p_subject,p_operator,1,false);
  PERFORM set_config('eaag.organization_id',p_org,true);
  previous:=audit.iam_p01_scoped_head(p_org);
 SELECT * INTO accepted FROM audit.iam_p01_append_scoped(
  p_event_id,'principal-change',p_occurred,p_operator,'identity.subject.admit',
  p_org,NULL,p_subject,'principal',p_event_id,p_digest,previous);
 END $$;
ALTER FUNCTION governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text)
 FROM PUBLIC,eaag_s03_identity,eaag_fp005_management,eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text) TO eaag_fp005_operator;

-- The new closed root runs as its narrow security-definer owner. It may call
-- only the named canonical chain helpers; no runtime gains direct Audit or IAM
-- table privileges and no historical writer is replaced.
GRANT EXECUTE ON FUNCTION audit.fp005_platform_chain_lock() TO eaag_s02_owner;
-- EXECUTE does not imply namespace USAGE. The enrollment root becomes
-- eaag_s02_owner before resolving its Audit callees; this NOLOGIN role is not
-- the bootstrap-owned Audit schema owner. No CREATE or runtime/table grant.
GRANT USAGE ON SCHEMA audit TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION audit.fp005_platform_chain_advance(bigint,text,text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION audit.integrity_status(text) TO eaag_s02_owner;
GRANT EXECUTE ON FUNCTION identity.iam_p01_authenticate(text) TO eaag_fp005_execution_owner;
GRANT EXECUTE ON FUNCTION audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text) TO eaag_s02_owner;

-- Fail the fresh schema transaction before fixtures if a transitive enrollment
-- prerequisite is missing. Catalog predicates do not invoke protected effects.
DO $h07_enrollment_envelope$
BEGIN
 IF NOT has_schema_privilege('eaag_s02_owner','audit','USAGE')
 OR NOT has_function_privilege('eaag_s02_owner','audit.fp005_platform_chain_lock()','EXECUTE')
 OR NOT has_function_privilege('eaag_s02_owner',
  'audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)',
  'EXECUTE')
 OR NOT has_schema_privilege('eaag_s06_audit_writer','audit','USAGE')
 OR NOT has_table_privilege('eaag_s06_audit_writer','audit.events','SELECT')
 OR NOT has_table_privilege('eaag_s06_audit_writer','audit.events','INSERT')
 OR NOT has_table_privilege('eaag_s06_audit_writer','audit.outbox','SELECT')
 OR NOT has_table_privilege('eaag_s06_audit_writer','audit.outbox','INSERT')
 OR NOT has_sequence_privilege('eaag_s06_audit_writer','audit.audit_sequence','USAGE')
 OR NOT has_function_privilege('eaag_s06_audit_writer','audit.fp005_platform_chain_advance(bigint,text,text)','EXECUTE')
 THEN
  RAISE EXCEPTION 'IAM enrollment owning capability envelope unavailable' USING ERRCODE='42501';
 END IF;
END $h07_enrollment_envelope$;
