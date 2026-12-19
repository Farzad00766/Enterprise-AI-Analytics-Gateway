-- ACC-01-R01. Additive, read-only owning capabilities after fp005_008.
-- No historical body, runtime table privilege, role membership or PUBLIC grant.
-- The Identity transaction owns the existing installation advisory lock.
GRANT SELECT ON organization.organizations,organization.workspaces
 TO eaag_s051_organization_read;
GRANT SELECT ON governance.platform_roles,governance.initial_platform_assignments
 TO eaag_s051_governance_read;
GRANT SELECT ON governance.roles,governance.role_permissions,governance.assignments,
 governance.permissions TO eaag_s051_governance_read;
GRANT EXECUTE ON FUNCTION identity.context_session(text)
 TO eaag_s051_governance_read;
GRANT EXECUTE ON FUNCTION organization.fp005_context_membership(text,text,text),
 organization.fp005_context_candidates(text,text)
 TO eaag_s051_organization_read;

CREATE FUNCTION organization.acc01_membership(p_digest text,p_org text,p_ws text)
RETURNS TABLE(principal_id varchar,organization_id varchar,workspace_id varchar,
 organization_status varchar,workspace_status varchar,
 organization_membership_version bigint,workspace_membership_version bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT * FROM organization.fp005_context_membership(p_digest,p_org,p_ws)
$$;
ALTER FUNCTION organization.acc01_membership(text,text,text)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_membership(text,text,text)
 TO eaag_s051_governance_read;

-- Governance reads only its tables and the owning membership/session ports.
CREATE FUNCTION governance.acc01_roles(p_digest text,p_org text,p_ws text)
RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,
 permissions jsonb)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.principal_type,a.version,r.role_id,r.name,r.version,
 (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,
 'scope',p.scope_type) ORDER BY rp.permission_id)
 FROM governance.role_permissions rp JOIN governance.permissions p
 ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
 WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id)
 FROM organization.acc01_membership(p_digest,p_org,p_ws) m
 JOIN governance.assignments a ON a.organization_id=m.organization_id
 AND a.principal_id=m.principal_id AND a.principal_type='human-user'
 AND a.status='active'
 AND a.scope_type=CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END
 AND a.workspace_id IS NOT DISTINCT FROM p_ws
 JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
 AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id
 UNION ALL
 SELECT a.assignment_id,a.principal_id,a.principal_type,a.version,r.role_id,r.name,r.version,
 jsonb_build_array(jsonb_build_object('id','organization.create',
 'action','organization.create','scope','platform'))
 FROM identity.context_session(p_digest) s
 JOIN governance.initial_platform_assignments a ON a.principal_id=s.principal_id
 AND a.principal_type='human-user' AND a.status='active' AND a.scope_type='platform'
 JOIN governance.platform_roles r ON r.role_id=a.role_id AND r.scope_type='platform'
 AND r.permissions='["organization.create"]'::jsonb AND r.version=1
 WHERE p_org IS NULL AND p_ws IS NULL
$$;
ALTER FUNCTION governance.acc01_roles(text,text,text) OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.acc01_roles(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.acc01_roles(text,text,text)
 TO eaag_s03_identity,eaag_s051_organization_read;
GRANT USAGE ON SCHEMA governance TO eaag_s051_organization_read;

CREATE FUNCTION organization.acc01_candidates(p_digest text,p_org text)
RETURNS TABLE(organization_id varchar,workspace_id varchar)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT * FROM organization.fp005_context_candidates(p_digest,p_org)
$$;
ALTER FUNCTION organization.acc01_candidates(text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_candidates(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_candidates(text,text) TO eaag_s03_identity;

-- These are capability-scoped projections, not grants on the private repository
-- primitives. SQL filters membership AND read permission before returning a row.
CREATE FUNCTION organization.acc01_organization(p_digest text,p_org text)
RETURNS SETOF organization.organizations
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT o.* FROM organization.organizations o WHERE o.organization_id=p_org
 AND EXISTS(SELECT 1 FROM governance.acc01_roles(p_digest,p_org,NULL) r
 CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
 WHERE p->>'action'='organization.read' AND p->>'scope'='organization')
$$;
CREATE FUNCTION organization.acc01_workspace(p_digest text,p_org text,p_ws text)
RETURNS SETOF organization.workspaces
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT w.* FROM organization.workspaces w
 WHERE w.organization_id=p_org AND w.workspace_id=p_ws
 AND EXISTS(SELECT 1 FROM governance.acc01_roles(p_digest,p_org,p_ws) r
 CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
 WHERE p->>'action'='workspace.read' AND p->>'scope'='workspace')
$$;
ALTER FUNCTION organization.acc01_organization(text,text) OWNER TO eaag_s051_organization_read;
ALTER FUNCTION organization.acc01_workspace(text,text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_organization(text,text),
 organization.acc01_workspace(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_organization(text,text),
 organization.acc01_workspace(text,text,text) TO eaag_s03_identity;

-- Fixed owning locks, never a caller-provided table/statement. READ COMMITTED
-- observes revocation completed before lock acquisition. The function owner
-- (eaag_s02_owner) owns the protected tables, so SHARE blocks concurrent writes
-- without granting runtime table access. Lock order matches FP005: identity,
-- organization, governance. Locks last until the physical root ends.
CREATE FUNCTION organization.acc01_read_lock() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF session_user<>'eaag_s03_identity'
 OR current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION 'read profile denied' USING ERRCODE='42501';
 END IF;
 LOCK TABLE identity.principals,identity.credentials,identity.sessions IN SHARE MODE;
 LOCK TABLE organization.organizations,organization.workspaces,
 organization.organization_memberships,organization.workspace_memberships IN SHARE MODE;
 LOCK TABLE governance.roles,governance.role_permissions,governance.assignments,
 governance.permissions,governance.platform_roles,
 governance.initial_platform_assignments IN SHARE MODE;
END $$;
ALTER FUNCTION organization.acc01_read_lock() OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.acc01_read_lock() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_read_lock() TO eaag_s03_identity;
