-- Private source primitives only. No runtime EXECUTE, role or table grants.
-- INVOKER intentionally needs future reviewed owning capability composition.
CREATE FUNCTION identity.fp005_context_lock() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(310016);
 LOCK TABLE identity.principals,identity.credentials,identity.sessions IN SHARE MODE;
END $$;
CREATE FUNCTION organization.fp005_context_lock() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 LOCK TABLE organization.organizations,organization.workspaces,
 organization.organization_memberships,organization.workspace_memberships IN SHARE MODE;
END $$;
CREATE FUNCTION governance.fp005_context_lock() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 LOCK TABLE governance.roles,governance.role_permissions,governance.assignments,
 governance.permissions,governance.platform_roles,
 governance.initial_platform_assignments IN SHARE MODE;
END $$;

CREATE FUNCTION organization.fp005_context_membership(p_digest text,p_org text,p_ws text)
RETURNS TABLE(principal_id varchar,organization_id varchar,workspace_id varchar,
 organization_status varchar,workspace_status varchar,
 organization_membership_version bigint,workspace_membership_version bigint)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT auth.principal_id,o.organization_id,w.workspace_id,o.status,w.status,m.version,wm.version
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m
 ON m.principal_id=auth.principal_id AND m.organization_id=p_org AND m.status='active'
 JOIN organization.organizations o ON o.organization_id=m.organization_id
 LEFT JOIN organization.workspaces w ON w.organization_id=o.organization_id AND w.workspace_id=p_ws
 LEFT JOIN organization.workspace_memberships wm ON wm.organization_id=o.organization_id
 AND wm.workspace_id=w.workspace_id AND wm.principal_id=auth.principal_id AND wm.status='active'
 WHERE p_digest ~ '^[0-9a-f]{64}$' AND p_org ~ '^[a-z][a-z0-9._-]{0,127}$'
 AND (p_ws IS NULL OR (p_ws ~ '^[a-z][a-z0-9._-]{0,127}$'
 AND w.workspace_id IS NOT NULL AND wm.principal_id IS NOT NULL))
$$;
CREATE FUNCTION governance.fp005_context_roles(p_digest text,p_org text,p_ws text)
RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,permissions jsonb)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.principal_type,a.version,r.role_id,r.name,r.version,
 (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,'scope',p.scope_type)
 ORDER BY rp.permission_id) FROM governance.role_permissions rp
 LEFT JOIN governance.permissions p ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
 WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id)
 FROM organization.fp005_context_membership(p_digest,p_org,p_ws) m
 JOIN governance.assignments a ON a.organization_id=m.organization_id
 AND a.principal_id=m.principal_id AND a.principal_type='human-user' AND a.status='active'
 AND a.scope_type=CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END
 AND a.workspace_id IS NOT DISTINCT FROM p_ws
 JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
 AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id
 ORDER BY a.assignment_id
$$;
CREATE FUNCTION governance.fp005_context_platform(p_digest text)
RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,
 assignment_version bigint,role_id varchar,role_name varchar,role_version bigint,permissions jsonb)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.principal_type,a.version,r.role_id,r.name,r.version,
 jsonb_build_array(jsonb_build_object('id','organization.create','action','organization.create',
 'scope','platform'))
 FROM identity.context_session(p_digest) auth
 JOIN governance.initial_platform_assignments a ON a.principal_id=auth.principal_id
 AND a.status='active' AND a.scope_type='platform' AND a.principal_type='human-user'
 JOIN governance.platform_roles r ON r.role_id=a.role_id AND r.scope_type='platform'
 AND r.permissions='["organization.create"]'::jsonb AND r.version=1
 WHERE p_digest ~ '^[0-9a-f]{64}$'
$$;
ALTER FUNCTION identity.fp005_context_lock() OWNER TO eaag_s02_owner;
CREATE FUNCTION organization.fp005_context_candidates(p_digest text,p_org text)
RETURNS TABLE(organization_id varchar,workspace_id varchar)
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT m.organization_id,NULL::varchar AS workspace_id
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
 AND m.status='active'
 WHERE p_org IS NULL AND p_digest ~ '^[0-9a-f]{64}$'
 UNION ALL
 SELECT wm.organization_id,wm.workspace_id
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
 AND m.organization_id=p_org AND m.status='active'
 JOIN organization.workspace_memberships wm ON wm.organization_id=m.organization_id
 AND wm.principal_id=m.principal_id AND wm.status='active'
 WHERE p_org ~ '^[a-z][a-z0-9._-]{0,127}$' AND p_digest ~ '^[0-9a-f]{64}$'
 ORDER BY organization_id,workspace_id LIMIT 1025
$$;
ALTER FUNCTION organization.fp005_context_candidates(text,text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION organization.fp005_context_candidates(text,text)
 FROM PUBLIC,eaag_s03_identity;
ALTER FUNCTION organization.fp005_context_lock() OWNER TO eaag_s02_owner;
ALTER FUNCTION governance.fp005_context_lock() OWNER TO eaag_s02_owner;
ALTER FUNCTION organization.fp005_context_membership(text,text,text) OWNER TO eaag_s02_owner;
ALTER FUNCTION governance.fp005_context_roles(text,text,text) OWNER TO eaag_s02_owner;
ALTER FUNCTION governance.fp005_context_platform(text) OWNER TO eaag_s02_owner;
REVOKE ALL ON FUNCTION identity.fp005_context_lock() FROM PUBLIC,eaag_s03_identity;
REVOKE ALL ON FUNCTION organization.fp005_context_lock() FROM PUBLIC,eaag_s03_identity;
REVOKE ALL ON FUNCTION governance.fp005_context_lock() FROM PUBLIC,eaag_s03_identity;
REVOKE ALL ON FUNCTION organization.fp005_context_membership(text,text,text)
 FROM PUBLIC,eaag_s03_identity;
REVOKE ALL ON FUNCTION governance.fp005_context_roles(text,text,text) FROM PUBLIC,eaag_s03_identity;
REVOKE ALL ON FUNCTION governance.fp005_context_platform(text) FROM PUBLIC,eaag_s03_identity;
