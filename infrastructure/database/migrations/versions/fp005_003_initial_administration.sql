-- SEC-01 private storage primitives; no new runtime EXECUTE/table grants.
-- The application owns actor/operator authorization, Policy and mandatory Audit.
-- Only an eventual reviewed same-root capability may invoke this staged workflow.
-- Existing table constraints and FORCE RLS are unchanged.

DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM governance.permissions
  WHERE permission_id='workspace.create' AND scope_type='organization'
   AND action='workspace.create' AND owner='Organization Management') THEN
  RAISE EXCEPTION 'initial permission catalogue unavailable' USING ERRCODE='23514';
 END IF;
END $$;

-- Exactly the new FP005 domain registry entries. Fail on collisions rather than
-- silently replacing accepted permission semantics. No FP006 permissions.
INSERT INTO governance.permissions(permission_id,scope_type,action,owner) VALUES
 ('organization.list','organization','organization.list','Organization Management'),
 ('organization.read','organization','organization.read','Organization Management'),
 ('organization.update','organization','organization.update','Organization Management'),
 ('organization.suspend','organization','organization.suspend','Organization Management'),
 ('organization.reactivate','organization','organization.reactivate','Organization Management'),
 ('workspace.list','organization','workspace.list','Organization Management'),
 ('workspace.read','workspace','workspace.read','Organization Management'),
 ('workspace.update','workspace','workspace.update','Organization Management'),
 ('workspace.suspend','workspace','workspace.suspend','Organization Management'),
 ('workspace.reactivate','workspace','workspace.reactivate','Organization Management');

CREATE FUNCTION organization.fp005_initial_memberships(p_org text,p_ws text,p_subject text)
 RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF p_org IS NULL OR p_ws IS NULL OR p_subject IS NULL
  OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org
  OR NOT EXISTS(SELECT 1 FROM organization.organizations o
   JOIN organization.workspaces w ON w.organization_id=o.organization_id
   WHERE o.organization_id=p_org AND w.workspace_id=p_ws
    AND o.owner_id=p_subject AND w.owner_id=p_subject
    AND o.owner_type='human-user' AND w.owner_type='human-user'
    AND o.status='active' AND w.status='active' AND o.version=1 AND w.version=1
    AND o.created_at=o.updated_at AND w.created_at=w.updated_at AND o.created_at=w.created_at
    AND w.name='Default Workspace' AND w.business_timezone IS NULL AND w.policy_refs='[]'::jsonb)
  OR EXISTS(SELECT 1 FROM organization.workspaces w
    WHERE w.organization_id=p_org AND w.workspace_id<>p_ws)
  OR EXISTS(SELECT 1 FROM organization.organization_memberships m WHERE m.organization_id=p_org)
  OR EXISTS(SELECT 1 FROM organization.workspace_memberships m WHERE m.organization_id=p_org)
 THEN
  RAISE EXCEPTION 'initial memberships unavailable' USING ERRCODE='23514';
 END IF;
 INSERT INTO organization.organization_memberships(organization_id,principal_id,status,version)
 VALUES(p_org,p_subject,'active',1);
 INSERT INTO organization.workspace_memberships(
  organization_id,workspace_id,principal_id,status,version)
 VALUES(p_org,p_ws,p_subject,'active',1);
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION organization.fp005_initial_memberships(text,text,text) FROM PUBLIC, eaag_s03_identity;
ALTER FUNCTION organization.fp005_initial_memberships(text,text,text) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_initial_membership_facts(p_org text,p_ws text,p_subject text)
 RETURNS TABLE(org text,ws text,subject text,org_status text,org_version bigint,
  ws_status text,ws_version bigint)
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT m.organization_id::text,w.workspace_id::text,m.principal_id::text,
  m.status::text,m.version,w.status::text,w.version
 FROM organization.organization_memberships m
 JOIN organization.workspace_memberships w USING(organization_id,principal_id)
 WHERE m.organization_id=p_org AND w.workspace_id=p_ws AND m.principal_id=p_subject
  AND m.organization_id=nullif(current_setting('eaag.organization_id',true),'')
$$;
REVOKE ALL ON FUNCTION organization.fp005_initial_membership_facts(text,text,text) FROM PUBLIC, eaag_s03_identity;
ALTER FUNCTION organization.fp005_initial_membership_facts(text,text,text) OWNER TO eaag_s02_owner;

CREATE FUNCTION governance.fp005_initial_grants(
 p_org text,p_ws text,p_subject text,p_org_role text,p_ws_role text,
 p_org_assignment text,p_ws_assignment text)
 RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF p_org IS NULL OR p_ws IS NULL OR p_subject IS NULL
  OR nullif(current_setting('eaag.organization_id',true),'') IS DISTINCT FROM p_org
  OR (SELECT count(DISTINCT value) FROM unnest(ARRAY[
   p_org_role,p_ws_role,p_org_assignment,p_ws_assignment]) AS ids(value))<>4
  OR NOT EXISTS(SELECT 1 FROM organization.fp005_initial_membership_facts(p_org,p_ws,p_subject) f
    WHERE f.org=p_org AND f.ws=p_ws AND f.subject=p_subject
     AND f.org_status='active' AND f.ws_status='active' AND f.org_version=1 AND f.ws_version=1)
  OR EXISTS(SELECT 1 FROM governance.roles r WHERE r.organization_id=p_org)
  OR EXISTS(SELECT 1 FROM governance.assignments a WHERE a.organization_id=p_org)
 THEN
  RAISE EXCEPTION 'initial grants unavailable' USING ERRCODE='23514';
 END IF;
 INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version) VALUES
 (p_org,p_org_role,'Explicit initial management','organization',NULL,1),
 (p_org,p_ws_role,'Explicit initial management','workspace',p_ws,1);
 -- Closed literals, not caller-provided permission lists or general role management.
 INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type) VALUES
 (p_org,p_org_role,'organization.list','organization'),
 (p_org,p_org_role,'organization.read','organization'),
 (p_org,p_org_role,'organization.update','organization'),
 (p_org,p_org_role,'organization.suspend','organization'),
 (p_org,p_org_role,'organization.reactivate','organization'),
 (p_org,p_org_role,'workspace.create','organization'),
 (p_org,p_org_role,'workspace.list','organization'),
 (p_org,p_ws_role,'workspace.read','workspace'),
 (p_org,p_ws_role,'workspace.update','workspace'),
 (p_org,p_ws_role,'workspace.suspend','workspace'),
 (p_org,p_ws_role,'workspace.reactivate','workspace');
 INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,
  role_id,scope_type,workspace_id,version,status) VALUES
 (p_org,p_org_assignment,p_subject,'human-user',p_org_role,'organization',NULL,1,'active'),
 (p_org,p_ws_assignment,p_subject,'human-user',p_ws_role,'workspace',p_ws,1,'active');
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION governance.fp005_initial_grants(text,text,text,text,text,text,text) FROM PUBLIC, eaag_s03_identity;
ALTER FUNCTION governance.fp005_initial_grants(text,text,text,text,text,text,text)
 OWNER TO eaag_s02_owner;

CREATE FUNCTION governance.fp005_initial_grant_facts(p_org text,p_ws text,p_subject text)
 RETURNS TABLE(org text,ws text,subject text,principal_type text,assignment_id text,
  assignment_status text,assignment_version bigint,role_id text,role_name text,role_version bigint,
  scope_type text,permission_id text,permission_action text,permission_scope text,
  permission_owner text)
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT a.organization_id::text,a.workspace_id::text,a.principal_id::text,a.principal_type::text,
  a.assignment_id::text,a.status::text,a.version,r.role_id::text,r.name::text,r.version,
  a.scope_type::text,p.permission_id::text,p.action::text,p.scope_type::text,p.owner::text
 FROM governance.assignments a
 JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
  AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id
 JOIN governance.role_permissions rp ON rp.organization_id=r.organization_id
  AND rp.role_id=r.role_id AND rp.scope_type=r.scope_type
 JOIN governance.permissions p ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
 WHERE a.organization_id=p_org
  AND a.organization_id=nullif(current_setting('eaag.organization_id',true),'')
  AND EXISTS(SELECT 1 FROM organization.fp005_initial_membership_facts(p_org,p_ws,p_subject) f
    WHERE f.org_status='active' AND f.ws_status='active' AND f.org_version=1 AND f.ws_version=1)
 ORDER BY a.assignment_id,p.permission_id
$$;
REVOKE ALL ON FUNCTION governance.fp005_initial_grant_facts(text,text,text) FROM PUBLIC, eaag_s03_identity;
ALTER FUNCTION governance.fp005_initial_grant_facts(text,text,text) OWNER TO eaag_s02_owner;
