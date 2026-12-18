-- S01 private storage primitives. No application/runtime EXECUTE grant.
-- SECURITY INVOKER deliberately preserves caller privileges and existing FORCE RLS.
-- Do not expose these as management capabilities: S02-S05 must provide reviewed
-- transaction, scope, Policy, SEC01, continuity and mandatory Audit enforcement.
-- All existing table constraints/triggers remain in force. No role or RLS change.

CREATE FUNCTION organization.fp005_resource_org_get(p_org text)
 RETURNS SETOF organization.organizations
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT o.* FROM organization.organizations o WHERE o.organization_id=p_org
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_org_get(text) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_org_get(text) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_ws_get(p_org text,p_ws text)
 RETURNS SETOF organization.workspaces
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT w.* FROM organization.workspaces w
 WHERE w.organization_id=p_org AND w.workspace_id=p_ws
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_ws_get(text,text) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_ws_get(text,text) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_ws_selected(p_org text,p_ids text[])
 RETURNS SETOF organization.workspaces
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT w.* FROM organization.workspaces w
 WHERE w.organization_id=p_org AND cardinality(p_ids) BETWEEN 1 AND 100
 AND w.workspace_id=ANY(p_ids) ORDER BY w.workspace_id
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_ws_selected(text,text[]) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_ws_selected(text,text[]) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_org_add(
 p_org text,p_name text,p_owner text,p_owner_type text,p_status text,p_version bigint,
 p_created timestamptz,p_updated timestamptz,p_timezone text,p_locale text,
 p_retention text,p_locality text)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH added AS (
  INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,status,
   version,created_at,updated_at,business_timezone,locale,retention_policy_ref,locality_policy_ref)
  SELECT p_org,p_name,p_owner,p_owner_type,p_status,p_version,p_created,p_updated,
   p_timezone,p_locale,p_retention,p_locality
  WHERE p_status='active' AND p_version=1 AND p_created=p_updated
  RETURNING 1
 ) SELECT count(*)=1 FROM added
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_org_add(
 text,text,text,text,text,bigint,timestamptz,timestamptz,text,text,text,text) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_org_add(
 text,text,text,text,text,bigint,timestamptz,timestamptz,text,text,text,text) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_org_save(
 p_org text,p_name text,p_owner text,p_owner_type text,p_status text,p_version bigint,
 p_created timestamptz,p_updated timestamptz,p_timezone text,p_locale text,
 p_retention text,p_locality text,p_expected bigint)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH changed AS (
  UPDATE organization.organizations o SET name=p_name,status=p_status,version=p_version,
   updated_at=p_updated,business_timezone=p_timezone,locale=p_locale,
   retention_policy_ref=p_retention,locality_policy_ref=p_locality
  WHERE o.organization_id=p_org AND o.version=p_expected AND p_expected>0
   AND p_version::numeric=p_expected::numeric+1
   AND o.owner_id=p_owner AND o.owner_type=p_owner_type AND o.created_at=p_created
   AND o.updated_at<=p_updated AND p_status IN ('active','suspended')
   AND (o.status='active' OR (o.status='suspended' AND p_status='active'))
   AND (o.status=p_status OR (o.name=p_name AND o.business_timezone=p_timezone
    AND o.locale=p_locale AND o.retention_policy_ref IS NOT DISTINCT FROM p_retention
    AND o.locality_policy_ref IS NOT DISTINCT FROM p_locality))
  RETURNING 1
 ) SELECT count(*)=1 FROM changed
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_org_save(
 text,text,text,text,text,bigint,timestamptz,timestamptz,text,text,text,text,bigint) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_org_save(
 text,text,text,text,text,bigint,timestamptz,timestamptz,text,text,text,text,bigint)
 OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_ws_add(
 p_org text,p_ws text,p_name text,p_owner text,p_owner_type text,p_status text,p_version bigint,
 p_created timestamptz,p_updated timestamptz,p_timezone text,p_refs jsonb)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH added AS (
  INSERT INTO organization.workspaces(organization_id,workspace_id,name,owner_id,owner_type,
   status,version,created_at,updated_at,business_timezone,policy_refs)
  SELECT p_org,p_ws,p_name,p_owner,p_owner_type,p_status,p_version,p_created,p_updated,
   p_timezone,p_refs
  WHERE p_status='active' AND p_version=1 AND p_created=p_updated
   AND EXISTS(SELECT 1 FROM organization.organizations o
    WHERE o.organization_id=p_org AND o.status='active')
  RETURNING 1
 ) SELECT count(*)=1 FROM added
$$;
REVOKE ALL ON FUNCTION organization.fp005_resource_ws_add(
 text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_ws_add(
 text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb) OWNER TO eaag_s02_owner;

CREATE FUNCTION organization.fp005_resource_ws_save(
 p_org text,p_ws text,p_name text,p_owner text,p_owner_type text,p_status text,p_version bigint,
 p_created timestamptz,p_updated timestamptz,p_timezone text,p_refs jsonb,p_expected bigint)
 RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $$
 WITH changed AS (
  UPDATE organization.workspaces w SET name=p_name,status=p_status,version=p_version,
   updated_at=p_updated,business_timezone=p_timezone,policy_refs=p_refs
  WHERE w.organization_id=p_org AND w.workspace_id=p_ws AND w.version=p_expected
   AND p_expected>0 AND p_version::numeric=p_expected::numeric+1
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
REVOKE ALL ON FUNCTION organization.fp005_resource_ws_save(
 text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb,bigint) FROM PUBLIC;
ALTER FUNCTION organization.fp005_resource_ws_save(
 text,text,text,text,text,text,bigint,timestamptz,timestamptz,text,jsonb,bigint)
 OWNER TO eaag_s02_owner;
