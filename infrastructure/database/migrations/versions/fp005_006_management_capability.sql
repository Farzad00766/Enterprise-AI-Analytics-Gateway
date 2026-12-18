-- Forward capability envelope. No historical object body is rewritten except the two
-- explicitly authorized bounded CREATE OR REPLACE refinements below (audit isolation
-- and coordinated-writer allowlist). No runtime table grants, GUC authorization,
-- role membership expansion, trigger bypass or parallel audit store.
-- Roles eaag_fp005_approval_owner (NOLOGIN owner), eaag_fp005_operator (issuer) and
-- eaag_fp005_management (executor) are provisioned by the harness; operator and
-- management receive development-only LOGIN credentials only in the owned lab.

-- 1. Protected durable approval record -------------------------------------------------
CREATE TABLE governance.fp005_management_approvals (
 approval_id varchar(128) PRIMARY KEY CHECK (organization.valid_identifier(approval_id)),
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
 issued_at timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 consumed boolean NOT NULL DEFAULT false,
 consumed_at timestamptz,
 revoked boolean NOT NULL DEFAULT false,
 CHECK (isfinite(issued_at) AND isfinite(expires_at) AND expires_at > issued_at),
 CHECK (consumed = (consumed_at IS NOT NULL))
);
ALTER TABLE governance.fp005_management_approvals OWNER TO eaag_fp005_approval_owner;
ALTER TABLE governance.fp005_management_approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE governance.fp005_management_approvals FORCE ROW LEVEL SECURITY;
CREATE POLICY fp005_approval_owner_access ON governance.fp005_management_approvals
 TO eaag_fp005_approval_owner USING (true) WITH CHECK (true);
REVOKE ALL ON governance.fp005_management_approvals FROM PUBLIC;

-- Issuer must validate real active subjects through the existing closed eligibility.
GRANT EXECUTE ON FUNCTION identity.principal_eligibility(text) TO eaag_fp005_approval_owner;

-- 2. Authoritative approval issuance (operator boundary) ------------------------------
CREATE FUNCTION governance.fp005_issue_management_approval(
 p_approval text,p_actor text,p_actor_type text,p_operator text,p_subject text,
 p_operation text,p_org text,p_ws text,p_policy text,p_correlation text,
 p_issued timestamptz,p_expires timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE value text;
BEGIN
 IF session_user<>'eaag_fp005_operator' OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'operator issuance boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_operation IS NULL OR p_operation NOT IN (
  'organization.create','organization.initial-administration','organization.update',
  'organization.settings.update','organization.suspend','organization.reactivate',
  'workspace.create','workspace.update','workspace.settings.update',
  'workspace.suspend','workspace.reactivate') THEN
  RAISE EXCEPTION 'unsupported management approval operation' USING ERRCODE='42501';
 END IF;
 FOREACH value IN ARRAY ARRAY[p_approval,p_actor,p_operator,p_subject,p_policy,p_correlation] LOOP
  IF value IS NULL OR value !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
   RAISE EXCEPTION 'invalid approval identifier' USING ERRCODE='23514';
  END IF;
 END LOOP;
 IF p_org IS NOT NULL AND p_org !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  RAISE EXCEPTION 'invalid approval organization' USING ERRCODE='23514';
 END IF;
 IF p_ws IS NOT NULL AND p_ws !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  RAISE EXCEPTION 'invalid approval workspace' USING ERRCODE='23514';
 END IF;
 IF p_actor_type IS NULL OR p_actor_type NOT IN ('human-user','service-account') THEN
  RAISE EXCEPTION 'invalid approval actor type' USING ERRCODE='23514';
 END IF;
 IF p_issued IS NULL OR p_expires IS NULL OR NOT isfinite(p_issued) OR NOT isfinite(p_expires)
  OR p_issued>=p_expires OR p_expires>clock_timestamp()+interval '1 day' THEN
  RAISE EXCEPTION 'invalid approval validity' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM identity.principal_eligibility(p_subject) p
   WHERE p.status='active') THEN
  RAISE EXCEPTION 'inactive approval subject' USING ERRCODE='23514';
 END IF;
 INSERT INTO governance.fp005_management_approvals(
  approval_id,actor_id,actor_type,operator_id,subject_id,operation,organization_id,workspace_id,
  policy_ref,correlation_ref,issued_at,expires_at)
 VALUES(p_approval,p_actor,p_actor_type,p_operator,p_subject,p_operation,p_org,p_ws,
  p_policy,p_correlation,p_issued,p_expires);
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_issue_management_approval(text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION governance.fp005_issue_management_approval(text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_issue_management_approval(text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)
 TO eaag_fp005_operator;

-- 3. Independent verification and atomic consumption (management boundary) -----------
CREATE FUNCTION governance.fp005_consume_management_approval(
 p_approval text,p_actor text,p_subject text,p_operation text,p_org text,p_ws text,p_policy text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE rec governance.fp005_management_approvals;
BEGIN
 IF session_user<>'eaag_fp005_management' OR current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'management consumption boundary denied' USING ERRCODE='42501';
 END IF;
 IF p_approval IS NULL OR p_approval !~ '^[a-z][a-z0-9._-]{0,127}$' THEN
  RAISE EXCEPTION 'invalid approval reference' USING ERRCODE='23514';
 END IF;
 SELECT * INTO rec FROM governance.fp005_management_approvals
  WHERE approval_id=p_approval FOR UPDATE;
 IF NOT FOUND THEN
  RAISE EXCEPTION 'approval unavailable' USING ERRCODE='23514';
 END IF;
 IF rec.revoked OR rec.consumed OR rec.expires_at<=clock_timestamp()
  OR rec.actor_id IS DISTINCT FROM p_actor OR rec.subject_id IS DISTINCT FROM p_subject
  OR rec.operation IS DISTINCT FROM p_operation
  OR rec.organization_id IS DISTINCT FROM p_org OR rec.workspace_id IS DISTINCT FROM p_ws
  OR rec.policy_ref IS DISTINCT FROM p_policy THEN
  RAISE EXCEPTION 'approval binding mismatch' USING ERRCODE='23514';
 END IF;
 UPDATE governance.fp005_management_approvals
  SET consumed=true,consumed_at=clock_timestamp() WHERE approval_id=p_approval;
 RETURN true;
END $$;
ALTER FUNCTION governance.fp005_consume_management_approval(text,text,text,text,text,text,text)
 OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION governance.fp005_consume_management_approval(text,text,text,text,text,text,text)
 FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_consume_management_approval(text,text,text,text,text,text,text)
 TO eaag_fp005_management;

-- 4. Real capability readiness predicate (never a constant) --------------------------
CREATE FUNCTION organization.fp005_management_allowed()
RETURNS boolean LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname='governance' AND c.relname='fp005_management_approvals'
  AND c.relkind='r' AND c.relrowsecurity AND c.relforcerowsecurity) THEN RETURN false; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
  WHERE p.pronamespace='governance'::regnamespace
  AND p.proname IN ('fp005_issue_management_approval','fp005_consume_management_approval')
  AND p.prosecdef AND r.rolname='eaag_fp005_approval_owner'
  AND p.proconfig @> ARRAY['search_path=pg_catalog']) THEN RETURN false; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles r WHERE r.rolname='eaag_fp005_management'
  AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolinherit) THEN RETURN false; END IF;
 IF EXISTS(SELECT 1 FROM pg_proc p
  WHERE p.pronamespace='governance'::regnamespace
  AND p.proname IN ('fp005_issue_management_approval','fp005_consume_management_approval')
  AND EXISTS(SELECT 1 FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
   WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) THEN RETURN false; END IF;
 RETURN true;
END $$;
ALTER FUNCTION organization.fp005_management_allowed() OWNER TO eaag_fp005_approval_owner;
REVOKE ALL ON FUNCTION organization.fp005_management_allowed() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.fp005_management_allowed() TO eaag_s03_identity;

-- 5. Coordinated canonical Audit: accept READ COMMITTED (ordinary) and SERIALIZABLE -----
-- (coordinated). Only the isolation acceptance is refined; every validation, lock,
-- digest, chain and outbox behavior is byte-for-byte preserved.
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

-- 6. Coordinated-writer guard: security-equivalent refinement -------------------------
-- Add the bounded management executor to the SERIALIZABLE-gated coordinated writers.
CREATE OR REPLACE FUNCTION governance.coordinated_writer_guard() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE org text; actual_principal boolean:=false; managed boolean;
BEGIN
 IF TG_OP='DELETE' THEN org:=OLD.organization_id; ELSE org:=NEW.organization_id; END IF;
 SELECT EXISTS(SELECT 1 FROM governance.administrative_coverage c
  WHERE c.organization_id=org AND c.coordinated) INTO managed;
 IF TG_TABLE_NAME='administrative_coverage' AND TG_OP='INSERT' THEN
  NEW.coordinated:=(session_user IN ('eaag_s041_coordination','eaag_fp005_management'));
  managed:=managed OR NEW.coordinated;
 END IF;
 IF TG_TABLE_NAME IN ('organization_memberships','workspace_memberships') AND TG_OP='INSERT' THEN
  SELECT EXISTS(SELECT 1 FROM identity.principal_eligibility(NEW.principal_id)) INTO actual_principal;
  IF session_user IN ('eaag_s041_coordination','eaag_fp005_management') AND NOT EXISTS(
   SELECT 1 FROM identity.principal_eligibility(NEW.principal_id) p WHERE p.status='active') THEN
   RAISE EXCEPTION 'eligible principal required' USING ERRCODE='23514';
  END IF;
 END IF;
 IF (managed OR actual_principal) AND session_user NOT IN (
  'eaag_s041_coordination','eaag_fp005_management','eaag_s02_migrator','eaag_s02_admin') THEN
  RAISE EXCEPTION 'coordinated writer required' USING ERRCODE='42501';
 END IF;
 IF session_user IN ('eaag_s041_coordination','eaag_fp005_management')
  AND current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'serializable coordination required' USING ERRCODE='42501';
 END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END $$;

-- 7. Essential bounded grants (least privilege) ---------------------------------------
GRANT USAGE ON SCHEMA organization,governance,audit,identity
 TO eaag_fp005_management,eaag_fp005_operator;
GRANT EXECUTE ON FUNCTION identity.principal_eligibility(text)
 TO eaag_fp005_management,eaag_fp005_approval_owner;
-- Coordinated business-mutation and canonical-Audit writes for real subjects run through
-- a separate bounded SECURITY DEFINER execution entrypoint that is NOT defined here; the
-- INVOKER resource/audit primitives are deliberately not granted to this role because they
-- would require direct table access. This keeps the profile free of tenant/Audit table
-- privileges while the approval-consumption and isolation envelope remain enforceable now.
