-- Frozen Slice 02 candidate. No production security/audit/identity guarantee.
CREATE SCHEMA organization AUTHORIZATION eaag_s02_owner;
REVOKE ALL ON SCHEMA organization FROM PUBLIC;

CREATE FUNCTION organization.valid_identifier(value text) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
RETURN length(value) BETWEEN 1 AND 128
 AND value ~ '^[a-z][a-z0-9._-]*$' AND value !~ '[^a-z0-9._-]';

CREATE FUNCTION organization.valid_timezone(value text) RETURNS boolean
LANGUAGE sql STABLE STRICT
RETURN EXISTS (SELECT 1 FROM pg_catalog.pg_timezone_names WHERE name = value);

CREATE FUNCTION organization.valid_policy_refs(value jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT AS $$
DECLARE item jsonb;
BEGIN
 IF jsonb_typeof(value) <> 'array' THEN RETURN false; END IF;
 IF jsonb_array_length(value) > 256 THEN RETURN false; END IF;
 FOR item IN SELECT jsonb_array_elements(value) LOOP
  IF jsonb_typeof(item) <> 'object' THEN RETURN false; END IF;
  IF NOT (item ? 'resourceId' AND item ? 'revision')
     OR (item - 'resourceId' - 'revision') <> '{}'::jsonb THEN RETURN false; END IF;
  IF jsonb_typeof(item->'resourceId') <> 'string'
     OR jsonb_typeof(item->'revision') <> 'string'
     OR NOT organization.valid_identifier(item->>'resourceId')
     OR NOT organization.valid_identifier(item->>'revision') THEN RETURN false; END IF;
 END LOOP;
 RETURN true;
END $$;

CREATE TABLE organization.organizations (
 organization_id varchar(128) PRIMARY KEY,
 name varchar(512) NOT NULL,
 owner_id varchar(128) NOT NULL,
 owner_type varchar(32) NOT NULL,
 status varchar(16) NOT NULL,
 version bigint NOT NULL,
 created_at timestamptz NOT NULL,
 updated_at timestamptz NOT NULL,
 business_timezone varchar(512) NOT NULL,
 locale varchar(512) NOT NULL,
 retention_policy_ref varchar(128),
 locality_policy_ref varchar(128),
 CONSTRAINT org_identifiers CHECK (organization.valid_identifier(organization_id)
   AND organization.valid_identifier(owner_id)
   AND (retention_policy_ref IS NULL OR organization.valid_identifier(retention_policy_ref))
   AND (locality_policy_ref IS NULL OR organization.valid_identifier(locality_policy_ref))),
 CONSTRAINT org_text CHECK (length(name) BETWEEN 1 AND 512 AND length(locale) BETWEEN 1 AND 512
   AND length(business_timezone) BETWEEN 1 AND 512),
 CONSTRAINT org_status CHECK (status IN ('active', 'suspended')),
 CONSTRAINT org_owner_type CHECK (owner_type IN
   ('human-user','service-account','external-application','mcp-client','runtime-identity')),
 CONSTRAINT org_version CHECK (version > 0),
 CONSTRAINT org_timezone CHECK (organization.valid_timezone(business_timezone)),
 CONSTRAINT org_timestamps CHECK (isfinite(created_at) AND isfinite(updated_at)
   AND updated_at >= created_at)
);

CREATE TABLE organization.workspaces (
 workspace_id varchar(128) PRIMARY KEY,
 organization_id varchar(128) NOT NULL,
 name varchar(512) NOT NULL,
 owner_id varchar(128) NOT NULL,
 owner_type varchar(32) NOT NULL,
 status varchar(16) NOT NULL,
 version bigint NOT NULL,
 created_at timestamptz NOT NULL,
 updated_at timestamptz NOT NULL,
 business_timezone varchar(512),
 policy_refs jsonb NOT NULL,
 CONSTRAINT workspace_org_fk FOREIGN KEY (organization_id)
   REFERENCES organization.organizations(organization_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
 CONSTRAINT workspace_scoped_key UNIQUE (organization_id, workspace_id),
 CONSTRAINT workspace_identifiers CHECK (organization.valid_identifier(workspace_id)
   AND organization.valid_identifier(organization_id) AND organization.valid_identifier(owner_id)),
 CONSTRAINT workspace_text CHECK (length(name) BETWEEN 1 AND 512
   AND (business_timezone IS NULL OR length(business_timezone) BETWEEN 1 AND 512)),
 CONSTRAINT workspace_status CHECK (status IN ('active', 'archived')),
 CONSTRAINT workspace_owner_type CHECK (owner_type IN
   ('human-user','service-account','external-application','mcp-client','runtime-identity')),
 CONSTRAINT workspace_version CHECK (version > 0),
 CONSTRAINT workspace_timezone CHECK (business_timezone IS NULL
   OR organization.valid_timezone(business_timezone)),
 CONSTRAINT workspace_policies CHECK (organization.valid_policy_refs(policy_refs)),
 CONSTRAINT workspace_timestamps CHECK (isfinite(created_at) AND isfinite(updated_at)
   AND updated_at >= created_at)
);

-- No SECURITY DEFINER: these functions never acquire another role's authority.
CREATE FUNCTION organization.protect_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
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
 END IF;
 IF NEW.version <> OLD.version + 1 OR NEW.updated_at < OLD.updated_at THEN
  RAISE EXCEPTION 'invalid record transition' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER org_immutable BEFORE UPDATE ON organization.organizations
 FOR EACH ROW EXECUTE FUNCTION organization.protect_immutable();
CREATE TRIGGER workspace_immutable BEFORE UPDATE ON organization.workspaces
 FOR EACH ROW EXECUTE FUNCTION organization.protect_immutable();

ALTER TABLE organization.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization.organizations FORCE ROW LEVEL SECURITY;
ALTER TABLE organization.workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization.workspaces FORCE ROW LEVEL SECURITY;

CREATE POLICY org_read ON organization.organizations FOR SELECT
 TO eaag_s02_runtime, eaag_s02_platform
 USING (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
CREATE POLICY org_insert ON organization.organizations FOR INSERT TO eaag_s02_platform
 WITH CHECK (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
CREATE POLICY org_update ON organization.organizations FOR UPDATE TO eaag_s02_runtime
 USING (organization_id = nullif(current_setting('eaag.organization_id', true), ''))
 WITH CHECK (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
CREATE POLICY workspace_read ON organization.workspaces FOR SELECT TO eaag_s02_runtime
 USING (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
CREATE POLICY workspace_insert ON organization.workspaces FOR INSERT TO eaag_s02_runtime
 WITH CHECK (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
CREATE POLICY workspace_update ON organization.workspaces FOR UPDATE TO eaag_s02_runtime
 USING (organization_id = nullif(current_setting('eaag.organization_id', true), ''))
 WITH CHECK (organization_id = nullif(current_setting('eaag.organization_id', true), ''));
-- No DELETE policy and no DELETE grant. No platform access to workspace rows.

ALTER TABLE organization.organizations OWNER TO eaag_s02_owner;
ALTER TABLE organization.workspaces OWNER TO eaag_s02_owner;
REVOKE ALL ON ALL TABLES IN SCHEMA organization FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA organization FROM PUBLIC;
GRANT USAGE ON SCHEMA organization TO eaag_s02_runtime, eaag_s02_platform;
GRANT SELECT, UPDATE ON organization.organizations TO eaag_s02_runtime;
GRANT SELECT, INSERT, UPDATE ON organization.workspaces TO eaag_s02_runtime;
GRANT SELECT, INSERT ON organization.organizations TO eaag_s02_platform;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA organization TO eaag_s02_runtime, eaag_s02_platform;
