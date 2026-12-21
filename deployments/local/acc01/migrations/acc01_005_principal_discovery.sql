-- ACC-01-ORG-UX-R02. Read-only owning ports; no business or approval mutation.
-- Previous validated migration bodies and the existing creation executor stay frozen.
DO $$
BEGIN
 IF (SELECT count(*) FROM s02_migrations.alembic_version) <> 1
  OR (SELECT version_num FROM s02_migrations.alembic_version) IS DISTINCT FROM 'acc01_004'
  OR to_regprocedure('identity.acc01_active_human_summary(text)') IS NOT NULL
  OR to_regprocedure('organization.acc01_principal_discovery(text,text,text,integer,integer)') IS NOT NULL THEN
  RAISE EXCEPTION 'principal discovery predecessor mismatch' USING ERRCODE='23514';
 END IF;
END $$;

-- Identity owns the minimal active-human summary. No credential, email, session
-- or approval information. Only the offline Organization capability owner calls it.
GRANT SELECT(display_name) ON identity.principals TO eaag_s051_identity_read;
CREATE FUNCTION identity.acc01_active_human_summary(p_principal text)
 RETURNS TABLE(principal_id varchar,display_name varchar)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.principal_id,p.display_name FROM identity.principals p
 WHERE p.principal_id=p_principal AND p.status='active' AND p.principal_type='human-user'
 $$;
ALTER FUNCTION identity.acc01_active_human_summary(text) OWNER TO eaag_s051_identity_read;
REVOKE ALL ON FUNCTION identity.acc01_active_human_summary(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.acc01_active_human_summary(text) TO eaag_s051_organization_read;

-- Organization owns memberships and consumes Identity/Governance through ports.
-- Application Policy is independently mandatory; this SQL boundary additionally
-- enforces current session, owning Organization membership, active lifecycle and
-- explicit Organization-scoped workspace.create permission before any enumeration.
CREATE FUNCTION organization.acc01_principal_discovery(
 p_digest text,p_org text,p_search text,p_offset integer,p_limit integer)
 RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 DECLARE result jsonb;
 BEGIN
 IF p_search IS NULL OR length(p_search)>128 OR p_search ~ '[[:cntrl:]]'
  OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000
  OR p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 25 THEN
  RAISE EXCEPTION 'invalid bounded principal query' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(
  SELECT 1 FROM organization.acc01_membership(p_digest,p_org,NULL) m
  WHERE m.organization_status='active'
 ) OR NOT EXISTS(
  SELECT 1 FROM governance.acc01_roles(p_digest,p_org,NULL) r
  CROSS JOIN LATERAL jsonb_array_elements(r.permissions) p
  WHERE p->>'action'='workspace.create' AND p->>'scope'='organization'
 ) THEN
  RAISE EXCEPTION 'scoped principal discovery denied' USING ERRCODE='42501';
 END IF;
 WITH matches AS MATERIALIZED (
  SELECT s.principal_id,s.display_name FROM organization.organization_memberships m
  CROSS JOIN LATERAL identity.acc01_active_human_summary(m.principal_id) s
  WHERE m.organization_id=p_org AND m.status='active'
   AND (position(lower(p_search COLLATE "C") in lower(s.principal_id COLLATE "C"))>0
    OR position(lower(p_search COLLATE "C") in lower(s.display_name COLLATE "C"))>0)
 ), page AS (
  SELECT * FROM matches ORDER BY principal_id COLLATE "C" OFFSET p_offset LIMIT p_limit
 )
 SELECT jsonb_build_object(
  'items',coalesce((SELECT jsonb_agg(jsonb_build_object(
   'principalId',principal_id,'displayName',display_name) ORDER BY principal_id COLLATE "C")
   FROM page),'[]'::jsonb),
  'total',(SELECT count(*) FROM matches)
 ) INTO result;
 RETURN result;
 END $$;
ALTER FUNCTION organization.acc01_principal_discovery(text,text,text,integer,integer)
 OWNER TO eaag_s051_organization_read;
REVOKE ALL ON FUNCTION organization.acc01_principal_discovery(text,text,text,integer,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.acc01_principal_discovery(text,text,text,integer,integer)
 TO eaag_s03_identity;
