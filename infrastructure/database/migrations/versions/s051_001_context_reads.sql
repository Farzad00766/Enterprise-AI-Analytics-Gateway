-- All three owners are offline-provisioned NOLOGIN/NOBYPASSRLS, never runtime memberships.
GRANT USAGE ON SCHEMA identity TO eaag_s051_identity_read,eaag_s051_organization_read,eaag_s051_context;
GRANT USAGE ON SCHEMA organization TO eaag_s051_organization_read,eaag_s051_governance_read,eaag_s051_context;
GRANT USAGE ON SCHEMA governance TO eaag_s051_governance_read,eaag_s051_context;
GRANT SELECT(principal_id,principal_type,status,version) ON identity.principals TO eaag_s051_identity_read;
GRANT SELECT(principal_id,version,revoked) ON identity.credentials TO eaag_s051_identity_read;
GRANT SELECT(digest,principal_id,session_id,credential_version,issuer,audience,issued_at,
 expires_at,idle_expires_at,revoked) ON identity.sessions TO eaag_s051_identity_read;

CREATE FUNCTION identity.context_session(p_digest text)
 RETURNS TABLE(principal_id varchar,principal_type varchar,principal_version bigint,
 credential_version bigint,session_id varchar,issuer varchar,issued_at timestamptz,
 expires_at timestamptz,idle_expires_at timestamptz)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.principal_id,p.principal_type,p.version,c.version,s.session_id,s.issuer,s.issued_at,
 s.expires_at,s.idle_expires_at FROM identity.sessions s
 JOIN identity.principals p ON p.principal_id=s.principal_id
 JOIN identity.credentials c ON c.principal_id=p.principal_id
 WHERE s.digest=p_digest AND NOT s.revoked AND NOT c.revoked AND p.status='active'
 AND p.principal_type='human-user' AND s.credential_version=c.version AND s.audience='eaag-isolated'
 AND s.issuer='eaag-local-isolated'
 AND s.issued_at<=transaction_timestamp() AND s.expires_at>transaction_timestamp()
 AND s.idle_expires_at>transaction_timestamp()
$$;
ALTER FUNCTION identity.context_session(text) OWNER TO eaag_s051_identity_read;
REVOKE ALL ON FUNCTION identity.context_session(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.context_session(text) TO eaag_s051_context,eaag_s051_organization_read;

GRANT SELECT(organization_id,status,version) ON organization.organizations TO eaag_s051_organization_read;
GRANT SELECT(organization_id,workspace_id,status,version) ON organization.workspaces TO eaag_s051_organization_read;
GRANT SELECT(organization_id,principal_id,status,version) ON organization.organization_memberships TO eaag_s051_organization_read;
GRANT SELECT(organization_id,workspace_id,principal_id,status,version) ON organization.workspace_memberships TO eaag_s051_organization_read;
CREATE POLICY context_owner_read ON organization.organizations FOR SELECT TO eaag_s051_organization_read USING(true);
CREATE POLICY context_owner_read ON organization.workspaces FOR SELECT TO eaag_s051_organization_read USING(true);
CREATE POLICY context_owner_read ON organization.organization_memberships FOR SELECT TO eaag_s051_organization_read USING(true);
CREATE POLICY context_owner_read ON organization.workspace_memberships FOR SELECT TO eaag_s051_organization_read USING(true);

CREATE FUNCTION organization.context_membership(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(principal_id varchar,organization_id varchar,workspace_id varchar,
 organization_version bigint,workspace_version bigint,organization_membership_version bigint,
 workspace_membership_version bigint)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT auth.principal_id,o.organization_id,w.workspace_id,o.version,w.version,m.version,wm.version
 FROM identity.context_session(p_digest) auth
 JOIN organization.organization_memberships m ON m.principal_id=auth.principal_id
  AND m.organization_id=p_org AND m.status='active'
 JOIN organization.organizations o ON o.organization_id=m.organization_id AND o.status='active'
 LEFT JOIN organization.workspaces w ON w.organization_id=o.organization_id AND w.workspace_id=p_ws AND w.status='active'
 LEFT JOIN organization.workspace_memberships wm ON wm.organization_id=o.organization_id
  AND wm.workspace_id=w.workspace_id AND wm.principal_id=auth.principal_id AND wm.status='active'
 WHERE p_ws IS NULL OR (w.workspace_id IS NOT NULL AND wm.principal_id IS NOT NULL)
$$;
ALTER FUNCTION organization.context_membership(text,text,text) OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.context_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.context_membership(text,text,text) TO eaag_s051_context,eaag_s051_governance_read;

GRANT SELECT(assignment_id,organization_id,principal_id,principal_type,scope_type,workspace_id,status,version,role_id) ON governance.assignments TO eaag_s051_governance_read;
GRANT SELECT(organization_id,role_id,scope_type,workspace_id,name,version) ON governance.roles TO eaag_s051_governance_read;
GRANT SELECT(organization_id,role_id,permission_id,scope_type) ON governance.role_permissions TO eaag_s051_governance_read;
GRANT SELECT(permission_id,action,scope_type) ON governance.permissions TO eaag_s051_governance_read;
CREATE POLICY context_owner_read ON governance.assignments FOR SELECT TO eaag_s051_governance_read USING(true);
CREATE POLICY context_owner_read ON governance.roles FOR SELECT TO eaag_s051_governance_read USING(true);
CREATE POLICY context_owner_read ON governance.role_permissions FOR SELECT TO eaag_s051_governance_read USING(true);

CREATE FUNCTION governance.context_roles(p_digest text,p_org text,p_ws text)
 RETURNS TABLE(assignment_id varchar,principal_id varchar,principal_type varchar,assignment_version bigint,
 role_id varchar,role_name varchar,role_version bigint,permissions jsonb)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.assignment_id,a.principal_id,a.principal_type,a.version,r.role_id,r.name,r.version,
 (SELECT jsonb_agg(jsonb_build_object('id',rp.permission_id,'action',p.action,'scope',p.scope_type)
  ORDER BY rp.permission_id) FROM governance.role_permissions rp LEFT JOIN governance.permissions p
  ON p.permission_id=rp.permission_id AND p.scope_type=rp.scope_type
  WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id)
 FROM organization.context_membership(p_digest,p_org,p_ws) m
 JOIN governance.assignments a ON a.organization_id=m.organization_id AND a.principal_id=m.principal_id
  AND a.status='active'
  AND a.scope_type=CASE WHEN p_ws IS NULL THEN 'organization' ELSE 'workspace' END
  AND a.workspace_id IS NOT DISTINCT FROM p_ws
 LEFT JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
  AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id
 ORDER BY a.assignment_id
$$;
ALTER FUNCTION governance.context_roles(text,text,text) OWNER TO eaag_s051_governance_read;
REVOKE ALL ON FUNCTION governance.context_roles(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.context_roles(text,text,text) TO eaag_s051_context;
