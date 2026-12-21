-- ACC-01-ORG. Additive organization/workspace hierarchy foundation after acc01_002.
-- Historical migration bodies, accepted objects and existing tenant rows are preserved.
-- Existing workspaces remain root workspaces (parent_workspace_id NULL) and existing
-- assignments retain SELF semantics (inheritance_scope 'self'). No runtime table grant,
-- role membership, BYPASSRLS or PUBLIC execution is introduced.

DO $$
DECLARE ledger text;
BEGIN
 IF to_regclass('organization.workspaces') IS NULL
  OR to_regclass('governance.assignments') IS NULL
  OR to_regclass('s02_migrations.alembic_version') IS NULL THEN
  RAISE EXCEPTION 'organization hierarchy predecessor schema unavailable' USING ERRCODE='23514';
 END IF;
 SELECT version_num INTO ledger FROM s02_migrations.alembic_version;
 IF ledger IS DISTINCT FROM 'acc01_002' THEN
  RAISE EXCEPTION 'organization hierarchy predecessor revision mismatch' USING ERRCODE='23514';
 END IF;
 IF EXISTS(SELECT 1 FROM information_schema.columns
  WHERE table_schema='organization' AND table_name='workspaces'
   AND column_name='parent_workspace_id')
  OR EXISTS(SELECT 1 FROM information_schema.columns
  WHERE table_schema='governance' AND table_name='assignments'
   AND column_name='inheritance_scope') THEN
  RAISE EXCEPTION 'organization hierarchy object already exists' USING ERRCODE='23514';
 END IF;
END $$;

-- 1. Workspace hierarchy storage, same-Organization FK, depth/cycle trigger ------------
ALTER TABLE organization.workspaces
 ADD COLUMN parent_workspace_id varchar(128);
ALTER TABLE organization.workspaces
 ADD CONSTRAINT workspace_parent_fk
 FOREIGN KEY (organization_id, parent_workspace_id)
 REFERENCES organization.workspaces(organization_id, workspace_id)
 ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE organization.workspaces
 ADD CONSTRAINT workspace_parent_not_self CHECK (
  parent_workspace_id IS NULL
  OR (organization.valid_identifier(parent_workspace_id)
      AND parent_workspace_id <> workspace_id));
CREATE INDEX workspace_parent_idx ON organization.workspaces(organization_id, parent_workspace_id)
 WHERE parent_workspace_id IS NOT NULL;

CREATE OR REPLACE FUNCTION organization.protect_immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.organization_id IS DISTINCT FROM OLD.organization_id
  OR NEW.owner_id IS DISTINCT FROM OLD.owner_id OR NEW.owner_type IS DISTINCT FROM OLD.owner_type
  OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
  RAISE EXCEPTION 'immutable ownership metadata' USING ERRCODE='23514';
 END IF;
 IF TG_TABLE_NAME = 'workspaces' THEN
  IF NEW.workspace_id IS DISTINCT FROM OLD.workspace_id THEN
   RAISE EXCEPTION 'immutable workspace identity' USING ERRCODE='23514';
  END IF;
  IF NEW.parent_workspace_id IS DISTINCT FROM OLD.parent_workspace_id THEN
   RAISE EXCEPTION 'immutable workspace hierarchy' USING ERRCODE='23514';
  END IF;
 END IF;
 IF NEW.version <> OLD.version + 1 OR NEW.updated_at < OLD.updated_at THEN
  RAISE EXCEPTION 'invalid record transition' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION organization.protect_immutable() OWNER TO eaag_s02_owner;

-- INVOKER trigger keeps FORCE RLS in force under the caller's verified organization scope.
CREATE OR REPLACE FUNCTION organization.acc01_validate_workspace_parent() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE depth_count bigint; reached_root boolean;
BEGIN
 IF NEW.parent_workspace_id IS NULL THEN RETURN NEW; END IF;
 IF NEW.parent_workspace_id = NEW.workspace_id THEN
  RAISE EXCEPTION 'workspace cannot parent itself' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM organization.workspaces p
  WHERE p.organization_id=NEW.organization_id AND p.workspace_id=NEW.parent_workspace_id) THEN
  RAISE EXCEPTION 'parent workspace must exist in the same organization' USING ERRCODE='23514';
 END IF;
 WITH RECURSIVE chain(workspace_id,parent_workspace_id,depth,path) AS (
  SELECT p.workspace_id,p.parent_workspace_id,1,ARRAY[p.workspace_id]::varchar[]
  FROM organization.workspaces p
  WHERE p.organization_id=NEW.organization_id AND p.workspace_id=NEW.parent_workspace_id
  UNION ALL
  SELECT p.workspace_id,p.parent_workspace_id,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=NEW.organization_id AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 )
 SELECT count(*),coalesce(bool_or(parent_workspace_id IS NULL),false)
 INTO depth_count,reached_root FROM chain;
 -- Parent depth must be <= 7 so the new workspace depth (parent depth + 1) is <= 8.
 IF depth_count < 1 OR depth_count > 7 OR NOT reached_root THEN
  RAISE EXCEPTION 'workspace hierarchy invalid or depth exceeded' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION organization.acc01_validate_workspace_parent()
 OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.acc01_validate_workspace_parent() FROM PUBLIC;
CREATE TRIGGER workspace_parent_validate BEFORE INSERT OR UPDATE OF parent_workspace_id
 ON organization.workspaces FOR EACH ROW
 EXECUTE FUNCTION organization.acc01_validate_workspace_parent();

-- 2. Explicit permission assignment scope foundation ----------------------------------
ALTER TABLE governance.assignments
 ADD COLUMN inheritance_scope varchar(32) NOT NULL DEFAULT 'self';
ALTER TABLE governance.assignments
 ADD CONSTRAINT assignment_inheritance_scope_check CHECK (
  inheritance_scope IN ('self','descendants','self_and_descendants')
  AND (scope_type='workspace' OR inheritance_scope='self'));

-- 3. Effective lifecycle projections and operational context enforcement ---------------
CREATE OR REPLACE FUNCTION organization.scope_eligibility(p_org text,p_ws text DEFAULT NULL)
 RETURNS TABLE(organization_id varchar,workspace_id varchar,organization_status varchar,
 workspace_status varchar,organization_version bigint,workspace_version bigint)
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH RECURSIVE chain(workspace_id,parent_workspace_id,status,depth,path) AS (
  SELECT w.workspace_id,w.parent_workspace_id,w.status,1,ARRAY[w.workspace_id]::varchar[]
  FROM organization.workspaces w
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws
  UNION ALL
  SELECT p.workspace_id,p.parent_workspace_id,p.status,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=p_org AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 ), summary AS (
  SELECT count(*)::integer AS nodes,
   coalesce(bool_or(parent_workspace_id IS NULL),false) AS root_reached,
   coalesce(bool_and(status='active'),false) AS all_active,
   coalesce(max(depth),0)::integer AS depth
  FROM chain
 )
 SELECT o.organization_id,w.workspace_id,o.status,
  CASE WHEN p_ws IS NULL THEN NULL::varchar
   WHEN w.workspace_id IS NULL OR w.status<>'active' THEN coalesce(w.status,'suspended')::varchar
   WHEN o.status<>'active' THEN 'suspended'::varchar
   WHEN s.nodes<1 OR NOT s.root_reached OR NOT s.all_active OR s.depth>8 THEN 'suspended'::varchar
   ELSE 'active'::varchar END,
  o.version,w.version
 FROM organization.organizations o
 LEFT JOIN organization.workspaces w
  ON w.organization_id=o.organization_id AND w.workspace_id=p_ws
 CROSS JOIN summary s
 WHERE o.organization_id=p_org AND (p_ws IS NULL OR w.workspace_id IS NOT NULL)
 $$;
ALTER FUNCTION organization.scope_eligibility(text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.scope_eligibility(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.scope_eligibility(text,text)
 TO eaag_s041_coordination;

-- Operational context membership requires effective active organization, workspace
-- and every same-Organization ancestor. Stored states are never rewritten.
CREATE OR REPLACE FUNCTION organization.context_membership(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(principal_id varchar,organization_id varchar,workspace_id varchar,
 organization_version bigint,workspace_version bigint,organization_membership_version bigint,
 workspace_membership_version bigint)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH RECURSIVE chain(workspace_id,parent_workspace_id,status,depth,path) AS (
  SELECT w.workspace_id,w.parent_workspace_id,w.status,1,ARRAY[w.workspace_id]::varchar[]
  FROM organization.workspaces w
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws
  UNION ALL
  SELECT p.workspace_id,p.parent_workspace_id,p.status,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=p_org AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 ), summary AS (
  SELECT count(*)::integer AS nodes,
   coalesce(bool_or(parent_workspace_id IS NULL),false) AS root_reached,
   coalesce(bool_and(status='active'),false) AS all_active,
   coalesce(max(depth),0)::integer AS depth
  FROM chain
 )
 SELECT auth.principal_id,o.organization_id,w.workspace_id,o.version,w.version,m.version,wm.version
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
  AND m.organization_id=p_org AND m.status='active'
 JOIN organization.organizations o ON o.organization_id=m.organization_id AND o.status='active'
 LEFT JOIN organization.workspaces w ON w.organization_id=o.organization_id
  AND w.workspace_id=p_ws AND w.status='active'
 LEFT JOIN organization.workspace_memberships wm ON wm.organization_id=o.organization_id
  AND wm.workspace_id=w.workspace_id AND wm.principal_id=auth.principal_id AND wm.status='active'
 CROSS JOIN summary s
 WHERE p_ws IS NULL OR (
  w.workspace_id IS NOT NULL AND wm.principal_id IS NOT NULL
  AND s.nodes>=1 AND s.root_reached AND s.all_active AND s.depth<=8)
 $$;
ALTER FUNCTION organization.context_membership(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.context_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.context_membership(text,text,text)
 TO eaag_s051_context,eaag_s051_governance_read;

CREATE FUNCTION organization.context_workspace_ancestors(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(workspace_id varchar)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH RECURSIVE chain(workspace_id,parent_workspace_id,depth,path) AS (
  SELECT w.workspace_id,w.parent_workspace_id,1,ARRAY[w.workspace_id]::varchar[]
  FROM organization.workspaces w
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws
  UNION ALL
  SELECT p.workspace_id,p.parent_workspace_id,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=p_org AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 )
 SELECT c.workspace_id FROM chain c
 WHERE c.workspace_id<>p_ws
  AND EXISTS(SELECT 1 FROM organization.context_membership(p_digest,p_org,p_ws))
 $$;
ALTER FUNCTION organization.context_workspace_ancestors(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.context_workspace_ancestors(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.context_workspace_ancestors(text,text,text)
 TO eaag_s051_governance_read;

-- Hierarchy-aware operational candidate projection. Existing TARGET semantics remain
-- explicit; inherited rows expose their anchor role scope and inheritance mode.
CREATE FUNCTION governance.context_roles_scoped(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,
 permissions jsonb,role_scope_type varchar,role_workspace_id varchar,inheritance_scope varchar)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH selected AS (
  SELECT a.*
  FROM organization.context_membership(p_digest,p_org,p_ws) m
  JOIN governance.assignments a ON a.organization_id=m.organization_id
   AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  WHERE p_ws IS NULL
   AND a.scope_type='organization' AND a.workspace_id IS NULL
   AND a.inheritance_scope='self'
  UNION ALL
  SELECT a.*
  FROM organization.context_membership(p_digest,p_org,p_ws) m
  JOIN governance.assignments a ON a.organization_id=m.organization_id
   AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  WHERE p_ws IS NOT NULL AND a.scope_type='workspace'
   AND a.workspace_id=p_ws
   AND a.inheritance_scope IN ('self','self_and_descendants')
  UNION ALL
  SELECT a.*
  FROM organization.context_membership(p_digest,p_org,p_ws) m
  JOIN governance.assignments a ON a.organization_id=m.organization_id
   AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  JOIN organization.context_workspace_ancestors(p_digest,p_org,p_ws) anc
   ON anc.workspace_id=a.workspace_id
  WHERE p_ws IS NOT NULL AND a.scope_type='workspace'
   AND a.inheritance_scope IN ('descendants','self_and_descendants')
 )
 SELECT s.assignment_id,s.principal_id,s.principal_type,s.version,r.role_id,r.name,r.version,
  (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,'scope',p.scope_type)
    ORDER BY rp.permission_id)
   FROM governance.role_permissions rp JOIN governance.permissions p
    ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
   WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id),
  r.scope_type::varchar,r.workspace_id::varchar,s.inheritance_scope::varchar
 FROM selected s
 JOIN governance.roles r ON r.organization_id=s.organization_id AND r.role_id=s.role_id
  AND r.scope_type=s.scope_type AND r.workspace_id IS NOT DISTINCT FROM s.workspace_id
 ORDER BY s.assignment_id
 $$;
ALTER FUNCTION governance.context_roles_scoped(text,text,text)
 OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.context_roles_scoped(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.context_roles_scoped(text,text,text)
 TO eaag_s051_context;

-- Keep the historical context_roles signature/ACL while resolving explicit
-- descendant scope on acc01_003 targets. Older targets keep their original body.
CREATE OR REPLACE FUNCTION governance.context_roles(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,
 permissions jsonb)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT s.assignment_id,s.principal_id,s.principal_type,s.assignment_version,
  s.role_id,s.role_name,s.role_version,s.permissions
 FROM governance.context_roles_scoped(p_digest,p_org,p_ws) s
 $$;
ALTER FUNCTION governance.context_roles(text,text,text)
 OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.context_roles(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.context_roles(text,text,text)
 TO eaag_s051_context,eaag_fp005_approval_owner;

-- 4. Durable management projections and suspended-workspace recovery ------------------
-- Management recovery must still inspect/reactivate a suspended workspace; active
-- membership remains mandatory. Effective mutation gating happens in facts/policy.
CREATE OR REPLACE FUNCTION organization.acc01_membership(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(principal_id varchar,organization_id varchar,workspace_id varchar,
 organization_status varchar,workspace_status varchar,
 organization_membership_version bigint,workspace_membership_version bigint)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT auth.principal_id,o.organization_id,w.workspace_id,o.status,w.status,m.version,wm.version
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
  AND m.organization_id=p_org AND m.status='active'
 JOIN organization.organizations o ON o.organization_id=m.organization_id
 LEFT JOIN organization.workspaces w ON w.organization_id=o.organization_id
  AND w.workspace_id=p_ws
 LEFT JOIN organization.workspace_memberships wm ON wm.organization_id=o.organization_id
  AND wm.workspace_id=w.workspace_id AND wm.principal_id=auth.principal_id AND wm.status='active'
 WHERE p_digest ~ '^[0-9a-f]{64}$' AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
  AND (p_ws IS NULL OR (p_ws ~ '^[a-z][a-z0-9._-]{0,127}$'
   AND w.workspace_id IS NOT NULL AND wm.principal_id IS NOT NULL))
 $$;
ALTER FUNCTION organization.acc01_membership(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_membership(text,text,text)
 TO eaag_s03_identity,eaag_s051_governance_read;

CREATE FUNCTION organization.acc01_organization_status(p_digest text,p_org text)
 RETURNS varchar
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT o.status::varchar
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
  AND m.organization_id=p_org AND m.status='active'
 JOIN organization.organizations o ON o.organization_id=m.organization_id
 WHERE p_digest ~ '^[0-9a-f]{64}$' AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
 $$;
ALTER FUNCTION organization.acc01_organization_status(text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_organization_status(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_organization_status(text,text)
 TO eaag_s03_identity;

CREATE FUNCTION organization.acc01_workspace_lineage(p_digest text,p_org text,p_ws text)
 RETURNS SETOF organization.workspaces
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH RECURSIVE chain AS (
  SELECT w.*,0 AS depth,ARRAY[w.workspace_id]::varchar[] AS path
  FROM identity.context_session(p_digest) auth
  JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
   AND m.organization_id=p_org AND m.status='active'
  JOIN organization.workspaces w ON w.organization_id=m.organization_id
   AND w.workspace_id=p_ws
  JOIN organization.workspace_memberships wm ON wm.organization_id=w.organization_id
   AND wm.workspace_id=w.workspace_id AND wm.principal_id=auth.principal_id
   AND wm.status='active'
  WHERE p_digest ~ '^[0-9a-f]{64}$' AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
   AND p_ws ~ '^[a-z][a-z0-9._-]{0,127}$'
  UNION ALL
  SELECT p.*,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=c.organization_id AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 )
 SELECT workspace_id,organization_id,name,owner_id,owner_type,status,version,
  created_at,updated_at,business_timezone,policy_refs,parent_workspace_id
 FROM chain ORDER BY depth DESC
 $$;
ALTER FUNCTION organization.acc01_workspace_lineage(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_workspace_lineage(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_workspace_lineage(text,text,text)
 TO eaag_s03_identity,eaag_s051_governance_read;

CREATE FUNCTION governance.acc01_workspace_roles(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,
 permissions jsonb,role_scope_type varchar,role_workspace_id varchar,inheritance_scope varchar)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 WITH selected AS (
  SELECT a.*
  FROM organization.acc01_membership(p_digest,p_org,p_ws) m
  JOIN governance.assignments a ON a.organization_id=m.organization_id
   AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  WHERE p_ws IS NOT NULL AND a.scope_type='workspace' AND a.workspace_id=p_ws
   AND a.inheritance_scope IN ('self','self_and_descendants')
  UNION ALL
  SELECT a.*
  FROM organization.acc01_membership(p_digest,p_org,p_ws) m
  JOIN governance.assignments a ON a.organization_id=m.organization_id
   AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
  JOIN organization.acc01_workspace_lineage(p_digest,p_org,p_ws) lin
   ON lin.organization_id=m.organization_id AND lin.workspace_id=a.workspace_id
  WHERE p_ws IS NOT NULL AND a.scope_type='workspace' AND a.workspace_id<>p_ws
   AND a.inheritance_scope IN ('descendants','self_and_descendants')
 )
 SELECT s.assignment_id,s.principal_id,s.principal_type,s.version,r.role_id,r.name,r.version,
  (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,'scope',p.scope_type)
    ORDER BY rp.permission_id)
   FROM governance.role_permissions rp JOIN governance.permissions p
    ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
   WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id),
  r.scope_type::varchar,r.workspace_id::varchar,s.inheritance_scope::varchar
 FROM selected s
 JOIN governance.roles r ON r.organization_id=s.organization_id AND r.role_id=s.role_id
  AND r.scope_type=s.scope_type AND r.workspace_id IS NOT DISTINCT FROM s.workspace_id
 ORDER BY s.assignment_id
 $$;
ALTER FUNCTION governance.acc01_workspace_roles(text,text,text)
 OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.acc01_workspace_roles(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.acc01_workspace_roles(text,text,text)
 TO eaag_s03_identity,eaag_s051_organization_read;

CREATE OR REPLACE FUNCTION organization.acc01_workspace(p_digest text,p_org text,p_ws text)
RETURNS SETOF organization.workspaces
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT w.* FROM organization.workspaces w
 WHERE w.organization_id=p_org AND w.workspace_id=p_ws
 AND EXISTS(SELECT 1 FROM governance.acc01_workspace_roles(p_digest,p_org,p_ws) r
 CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
 WHERE p->>'action'='workspace.read' AND p->>'scope'='workspace')
$$;
ALTER FUNCTION organization.acc01_workspace(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_workspace(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_workspace(text,text,text)
 TO eaag_s03_identity;

-- 5. Hierarchy-aware workspace execution and effective lifecycle enforcement -----------
-- Existing workspace update entrypoint keeps its historical signature and payload
-- digest. Non-reactivation mutations require effective active lineage; stored
-- reactivation remains allowed while an ancestor/Organization is suspended.
CREATE OR REPLACE FUNCTION governance.fp005_execute_workspace_update(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_expected bigint,p_now timestamptz,p_name text,p_timezone text,p_policy_refs text,
 p_request_id text,p_event_id text,p_event_digest text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE correlation text; computed text; refs jsonb;
 cur organization.workspaces%ROWTYPE; org_status varchar; lineage_ok boolean;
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
 IF NOT FOUND THEN
  RAISE EXCEPTION 'owning organization unavailable' USING ERRCODE='40001';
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
 WITH RECURSIVE chain(workspace_id,parent_workspace_id,status,depth,path) AS (
  SELECT w.workspace_id,w.parent_workspace_id,w.status,1,ARRAY[w.workspace_id]::varchar[]
  FROM organization.workspaces w
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws
  UNION ALL
  SELECT p.workspace_id,p.parent_workspace_id,p.status,c.depth+1,c.path||p.workspace_id
  FROM chain c JOIN organization.workspaces p
   ON p.organization_id=p_org AND p.workspace_id=c.parent_workspace_id
  WHERE c.depth<8 AND NOT (p.workspace_id=ANY(c.path))
 ), lineage AS (
  SELECT count(*)::integer AS nodes,
   coalesce(bool_or(parent_workspace_id IS NULL),false) AS root_reached,
   coalesce(bool_and(status='active'),false) AS all_active,
   coalesce(max(depth),0)::integer AS depth
  FROM chain
 )
 SELECT (nodes>=1 AND root_reached AND all_active AND depth<=8 AND org_status='active')
 INTO lineage_ok FROM lineage;
 IF p_operation='workspace.update' THEN
  IF NOT lineage_ok OR cur.status<>'active' OR p_name IS NULL OR p_name=cur.name
   OR p_timezone IS DISTINCT FROM cur.business_timezone
   OR p_policy_refs IS NULL OR refs IS DISTINCT FROM cur.policy_refs THEN
   RAISE EXCEPTION 'invalid workspace rename payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET name=p_name,version=p_expected+1,updated_at=p_now
   WHERE organization_id=p_org AND workspace_id=p_ws AND version=p_expected;
 ELSIF p_operation='workspace.settings.update' THEN
  IF NOT lineage_ok OR cur.status<>'active' OR p_name IS DISTINCT FROM cur.name
   OR p_policy_refs IS NULL
   OR (p_timezone IS NOT DISTINCT FROM cur.business_timezone
    AND refs IS NOT DISTINCT FROM cur.policy_refs) THEN
   RAISE EXCEPTION 'invalid workspace settings payload' USING ERRCODE='23514';
  END IF;
  UPDATE organization.workspaces SET business_timezone=p_timezone,policy_refs=refs,
   version=p_expected+1,updated_at=p_now
   WHERE organization_id=p_org AND workspace_id=p_ws AND version=p_expected;
 ELSIF p_operation='workspace.suspend' THEN
  IF NOT lineage_ok OR cur.status<>'active' OR p_name IS DISTINCT FROM cur.name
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
 text,text,text) OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.fp005_execute_workspace_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.fp005_execute_workspace_update(
 text,text,text,text,text,text,text,text,text,text,bigint,timestamptz,text,text,text,
 text,text,text) TO eaag_fp005_management;

CREATE FUNCTION governance.acc01_execute_workspace_create(
 p_approval text,p_intent text,p_session text,p_actor text,p_actor_type text,
 p_subject text,p_operation text,p_org text,p_ws text,p_policy text,
 p_workspace_id text,p_parent_workspace_id text,p_name text,p_timezone text,
 p_policy_refs text,p_now timestamptz,p_request_id text,p_event_id text,p_event_digest text)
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
  OR p_name IS NULL OR length(p_name) NOT BETWEEN 1 AND 512
  OR p_policy_refs IS NULL OR p_now IS NULL OR NOT isfinite(p_now) THEN
  RAISE EXCEPTION 'workspace create execution denied' USING ERRCODE='42501';
 END IF;
 computed:=governance.fp005_management_payload_digest(ARRAY[
  'workspace.execution',p_operation,p_org,p_policy,p_workspace_id,p_parent_workspace_id,
  p_name,p_timezone,p_policy_refs,p_request_id,p_event_id]);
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
 VALUES(p_org,p_workspace_id,p_parent_workspace_id,p_name,p_subject,'human-user','active',1,
  p_now,p_now,p_timezone,refs);
 PERFORM governance.fp005_append_execution_audit(
  p_event_id,p_now,p_actor,'workspace.create',p_request_id,correlation,
  p_workspace_id,'workspace','v1',p_event_digest);
 RETURN true;
END $$;
ALTER FUNCTION governance.acc01_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text) OWNER TO eaag_fp005_execution_owner;
REVOKE ALL ON FUNCTION governance.acc01_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.acc01_execute_workspace_create(
 text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,
 text,text,text) TO eaag_fp005_management;

-- 6. Legacy private resource primitives with optional parent (INVOKER only) ----------
CREATE FUNCTION organization.acc01_resource_ws_add(
 p_org text,p_ws text,p_parent text,p_name text,p_owner text,p_owner_type text,
 p_status text,p_version bigint,p_created timestamptz,p_updated timestamptz,
 p_timezone text,p_refs jsonb)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH added AS (
  INSERT INTO organization.workspaces(organization_id,workspace_id,parent_workspace_id,
   name,owner_id,owner_type,status,version,created_at,updated_at,business_timezone,policy_refs)
  SELECT p_org,p_ws,p_parent,p_name,p_owner,p_owner_type,p_status,p_version,p_created,
   p_updated,p_timezone,p_refs
  WHERE p_status='active' AND p_version=1 AND p_created=p_updated
   AND EXISTS(SELECT 1 FROM organization.organizations o
    WHERE o.organization_id=p_org AND o.status='active')
  RETURNING 1
 ) SELECT count(*)=1 FROM added
 $$;
ALTER FUNCTION organization.acc01_resource_ws_add(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb)
 OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.acc01_resource_ws_add(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_resource_ws_add(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb)
 TO eaag_s02_runtime,eaag_s02_platform;

CREATE FUNCTION organization.acc01_resource_ws_save(
 p_org text,p_ws text,p_parent text,p_name text,p_owner text,p_owner_type text,
 p_status text,p_version bigint,p_created timestamptz,p_updated timestamptz,
 p_timezone text,p_refs jsonb,p_expected bigint)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH changed AS (
  UPDATE organization.workspaces w SET name=p_name,status=p_status,version=p_version,
   updated_at=p_updated,business_timezone=p_timezone,policy_refs=p_refs
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws AND w.version=p_expected
   AND p_expected>0 AND p_version::numeric=p_expected::numeric+1
   AND w.parent_workspace_id IS NOT DISTINCT FROM p_parent
   AND w.owner_id=p_owner AND w.owner_type=p_owner_type AND w.created_at=p_created
   AND w.updated_at<=p_updated AND p_status IN ('active','suspended')
   AND (w.status='active' OR (w.status='suspended' AND p_status='active'))
   AND (w.status=p_status OR (w.name=p_name
    AND w.business_timezone IS NOT DISTINCT FROM p_timezone AND w.policy_refs=p_refs))
   AND EXISTS(SELECT 1 FROM organization.organizations o
    WHERE o.organization_id=p_org AND o.status='active')
  RETURNING 1
 ) SELECT count(*)=1 FROM changed
 $$;
ALTER FUNCTION organization.acc01_resource_ws_save(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb,bigint)
 OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.acc01_resource_ws_save(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb,bigint)
 FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_resource_ws_save(
 text,text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb,bigint)
 TO eaag_s02_runtime,eaag_s02_platform;
