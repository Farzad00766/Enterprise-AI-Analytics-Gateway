CREATE SCHEMA governance AUTHORIZATION eaag_s02_owner;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;
CREATE TABLE organization.organization_memberships (
 organization_id varchar(128) NOT NULL REFERENCES organization.organizations ON DELETE RESTRICT,
 principal_id varchar(128) NOT NULL CHECK(organization.valid_identifier(principal_id)),
 status varchar(16) NOT NULL CHECK(status IN ('active','revoked')),
 version bigint NOT NULL CHECK(version>0), PRIMARY KEY(organization_id,principal_id)
);
CREATE TABLE organization.workspace_memberships (
 organization_id varchar(128) NOT NULL, workspace_id varchar(128) NOT NULL,
 principal_id varchar(128) NOT NULL, status varchar(16) NOT NULL CHECK(status IN ('active','revoked')),
 version bigint NOT NULL CHECK(version>0), PRIMARY KEY(organization_id,workspace_id,principal_id),
 FOREIGN KEY(organization_id,workspace_id) REFERENCES organization.workspaces(organization_id,workspace_id),
 FOREIGN KEY(organization_id,principal_id) REFERENCES organization.organization_memberships
);
CREATE TABLE governance.permissions (
 permission_id varchar(128) PRIMARY KEY, scope_type varchar(16) NOT NULL,
 action varchar(128) NOT NULL, owner varchar(128) NOT NULL,
 UNIQUE(permission_id,scope_type)
);
INSERT INTO governance.permissions VALUES
 ('organization.create','platform','organization.create','Organization Management'),
 ('membership.manage','organization','membership.manage','Organization Management'),
 ('role.manage','organization','role.manage','Governance'),
 ('workspace.create','organization','workspace.create','Organization Management'),
 ('workspace.manage','workspace','workspace.manage','Organization Management');
CREATE TABLE governance.roles (
 organization_id varchar(128) NOT NULL REFERENCES organization.organizations,
 role_id varchar(128) NOT NULL CHECK(organization.valid_identifier(role_id)),
 name varchar(512) NOT NULL CHECK(length(name)>0), scope_type varchar(16) NOT NULL CHECK(scope_type IN ('organization','workspace')),
 workspace_id varchar(128), version bigint NOT NULL CHECK(version>0),
 PRIMARY KEY(organization_id,role_id),
 FOREIGN KEY(organization_id,workspace_id) REFERENCES organization.workspaces(organization_id,workspace_id),
 CHECK((scope_type='organization' AND workspace_id IS NULL) OR (scope_type='workspace' AND workspace_id IS NOT NULL)),
 UNIQUE(organization_id,role_id,scope_type)
);
CREATE TABLE governance.role_permissions (
 organization_id varchar(128) NOT NULL,role_id varchar(128) NOT NULL,
 permission_id varchar(128) NOT NULL,scope_type varchar(16) NOT NULL,
 PRIMARY KEY(organization_id,role_id,permission_id),
 FOREIGN KEY(organization_id,role_id,scope_type) REFERENCES governance.roles(organization_id,role_id,scope_type),
 FOREIGN KEY(permission_id,scope_type) REFERENCES governance.permissions(permission_id,scope_type)
);
CREATE TABLE governance.assignments (
 organization_id varchar(128) NOT NULL, assignment_id varchar(128) NOT NULL CHECK(organization.valid_identifier(assignment_id)),
 principal_id varchar(128) NOT NULL, principal_type varchar(32) NOT NULL CHECK(principal_type IN ('human-user','service-account','external-application','mcp-client','runtime-identity')),
 role_id varchar(128) NOT NULL, scope_type varchar(16) NOT NULL, workspace_id varchar(128),
 version bigint NOT NULL CHECK(version>0), status varchar(16) NOT NULL CHECK(status IN ('active','revoked')),
 PRIMARY KEY(organization_id,assignment_id),
 FOREIGN KEY(organization_id,role_id,scope_type) REFERENCES governance.roles(organization_id,role_id,scope_type),
 FOREIGN KEY(organization_id,principal_id) REFERENCES organization.organization_memberships,
 FOREIGN KEY(organization_id,workspace_id,principal_id) REFERENCES organization.workspace_memberships,
 CHECK((scope_type='organization' AND workspace_id IS NULL) OR (scope_type='workspace' AND workspace_id IS NOT NULL))
);
CREATE UNIQUE INDEX assignment_unique_org ON governance.assignments(organization_id,principal_id,role_id) WHERE workspace_id IS NULL;
CREATE UNIQUE INDEX assignment_unique_workspace ON governance.assignments(organization_id,workspace_id,principal_id,role_id) WHERE workspace_id IS NOT NULL;
CREATE TABLE governance.administrative_coverage (
 organization_id varchar(128) PRIMARY KEY REFERENCES organization.organizations,
 permissions jsonb NOT NULL CHECK(jsonb_typeof(permissions)='array' AND jsonb_array_length(permissions)>0)
);
CREATE FUNCTION governance.immutable_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.organization_id IS DISTINCT FROM OLD.organization_id
  OR (to_jsonb(NEW)-'version'-'status'-'permissions'-'name') IS DISTINCT FROM
     (to_jsonb(OLD)-'version'-'status'-'permissions'-'name')
  OR NEW.version<>OLD.version+1 THEN
  RAISE EXCEPTION 'immutable ownership or invalid version' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER org_member_transition BEFORE UPDATE ON organization.organization_memberships FOR EACH ROW EXECUTE FUNCTION governance.immutable_record();
CREATE TRIGGER ws_member_transition BEFORE UPDATE ON organization.workspace_memberships FOR EACH ROW EXECUTE FUNCTION governance.immutable_record();
CREATE TRIGGER role_transition BEFORE UPDATE ON governance.roles FOR EACH ROW EXECUTE FUNCTION governance.immutable_record();
CREATE TRIGGER assignment_transition BEFORE UPDATE ON governance.assignments FOR EACH ROW EXECUTE FUNCTION governance.immutable_record();
DO $$ DECLARE target text; BEGIN
 FOREACH target IN ARRAY ARRAY['organization.organization_memberships','organization.workspace_memberships',
 'governance.roles','governance.role_permissions','governance.assignments','governance.administrative_coverage'] LOOP
 EXECUTE format('ALTER TABLE %s OWNER TO eaag_s02_owner',target);
 EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',target);
 EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',target);
 -- Role provisioning/grants are separate; PUBLIC policies still need explicit table grants.
 EXECUTE format('CREATE POLICY scope_read ON %s FOR SELECT USING (organization_id=nullif(current_setting(''eaag.organization_id'',true),''''))',target);
 EXECUTE format('CREATE POLICY scope_insert ON %s FOR INSERT WITH CHECK (organization_id=nullif(current_setting(''eaag.organization_id'',true),''''))',target);
 EXECUTE format('CREATE POLICY scope_update ON %s FOR UPDATE USING (organization_id=nullif(current_setting(''eaag.organization_id'',true),'''')) WITH CHECK (organization_id=nullif(current_setting(''eaag.organization_id'',true),''''))',target);
 END LOOP;
END $$;
ALTER TABLE governance.permissions OWNER TO eaag_s02_owner;
CREATE POLICY binding_replace ON governance.role_permissions FOR DELETE
 USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));
REVOKE ALL ON ALL TABLES IN SCHEMA governance FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA governance FROM PUBLIC;
