-- Capability owners must be provisioned NOLOGIN, non-owner, NOBYPASSRLS, no runtime members.
ALTER TABLE governance.administrative_coverage ADD COLUMN coordinated boolean NOT NULL DEFAULT false;
GRANT USAGE ON SCHEMA identity TO eaag_s041_identity_cap, eaag_s041_governance_cap, eaag_s041_coordination;
GRANT USAGE ON SCHEMA governance, organization TO eaag_s041_identity_cap, eaag_s041_governance_cap;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s041_governance_cap;
GRANT SELECT(principal_id,principal_type,status,version) ON identity.principals TO eaag_s041_identity_cap;
GRANT UPDATE(status,version) ON identity.principals TO eaag_s041_identity_cap;
GRANT SELECT(principal_id),UPDATE(revoked) ON identity.sessions TO eaag_s041_identity_cap;
GRANT SELECT ON governance.administrative_coverage,governance.assignments,governance.roles,
 governance.role_permissions,organization.organization_memberships TO eaag_s041_governance_cap;
CREATE POLICY coordination_scope_read ON organization.organizations FOR SELECT TO eaag_s041_coordination
 USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY coordination_scope_read ON organization.workspaces FOR SELECT TO eaag_s041_coordination
 USING(organization_id=nullif(current_setting('eaag.organization_id',true),''));
CREATE POLICY coordination_cap_read ON governance.administrative_coverage FOR SELECT TO eaag_s041_governance_cap USING(true);
CREATE POLICY coordination_cap_read ON governance.assignments FOR SELECT TO eaag_s041_governance_cap USING(true);
CREATE POLICY coordination_cap_read ON governance.roles FOR SELECT TO eaag_s041_governance_cap USING(true);
CREATE POLICY coordination_cap_read ON governance.role_permissions FOR SELECT TO eaag_s041_governance_cap USING(true);
CREATE POLICY coordination_cap_read ON organization.organization_memberships FOR SELECT TO eaag_s041_governance_cap USING(true);

CREATE FUNCTION identity.principal_eligibility(p_id text)
 RETURNS TABLE(principal_id varchar,principal_type varchar,status varchar,version bigint)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.principal_id,p.principal_type,p.status,p.version FROM identity.principals p
 WHERE p.principal_id=p_id
$$;
ALTER FUNCTION identity.principal_eligibility(text) OWNER TO eaag_s041_identity_cap;
REVOKE ALL ON FUNCTION identity.principal_eligibility(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.principal_eligibility(text) TO eaag_s041_coordination,eaag_s041_governance_cap;

-- Organization-owned projection stays RLS-scoped (SECURITY INVOKER), including workspace ownership.
CREATE FUNCTION organization.scope_eligibility(p_org text,p_ws text DEFAULT NULL)
 RETURNS TABLE(organization_id varchar,workspace_id varchar,organization_status varchar,
 workspace_status varchar,organization_version bigint,workspace_version bigint)
 LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
 SELECT o.organization_id,w.workspace_id,o.status,w.status,o.version,w.version
 FROM organization.organizations o LEFT JOIN organization.workspaces w
 ON w.organization_id=o.organization_id AND w.workspace_id=p_ws
 WHERE o.organization_id=p_org AND (p_ws IS NULL OR w.workspace_id IS NOT NULL)
$$;
REVOKE ALL ON FUNCTION organization.scope_eligibility(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION organization.scope_eligibility(text,text) TO eaag_s041_coordination;

CREATE FUNCTION governance.subject_is_managed(p_id text) RETURNS boolean
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT 1 FROM organization.organization_memberships m
 JOIN governance.administrative_coverage c USING(organization_id)
 WHERE m.principal_id=p_id AND c.coordinated)
$$;
ALTER FUNCTION governance.subject_is_managed(text) OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.subject_is_managed(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s03_identity,eaag_s041_identity_cap;

CREATE FUNCTION governance.lock_subject_organizations(p_id text) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE org text;
BEGIN
 IF current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'serializable coordination required' USING ERRCODE='42501';
 END IF;
 -- All memberships, including unenrolled/revoked ones, protect discovery/enrollment races.
 FOR org IN SELECT DISTINCT m.organization_id FROM organization.organization_memberships m
  WHERE m.principal_id=p_id ORDER BY m.organization_id LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended(org,404));
 END LOOP;
END $$;
ALTER FUNCTION governance.lock_subject_organizations(text) OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.lock_subject_organizations(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.lock_subject_organizations(text) TO eaag_s041_identity_cap;

CREATE FUNCTION governance.assert_subject_continuity(p_id text) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE coverage record;
BEGIN
 FOR coverage IN SELECT c.organization_id,c.permissions FROM governance.administrative_coverage c
  WHERE c.coordinated AND EXISTS(SELECT 1 FROM organization.organization_memberships m
   WHERE m.organization_id=c.organization_id AND m.principal_id=p_id) LOOP
  IF NOT EXISTS (
   SELECT 1 FROM organization.organization_memberships m
   CROSS JOIN LATERAL identity.principal_eligibility(m.principal_id) p
   WHERE m.organization_id=coverage.organization_id AND m.status='active' AND p.status='active'
   AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements_text(coverage.permissions) required(permission_id)
    WHERE NOT EXISTS(SELECT 1 FROM governance.assignments a
     JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id
     JOIN governance.role_permissions rp ON rp.organization_id=r.organization_id AND rp.role_id=r.role_id
     WHERE a.organization_id=m.organization_id AND a.principal_id=m.principal_id
      AND a.principal_type=p.principal_type AND a.status='active' AND a.scope_type='organization'
      AND a.workspace_id IS NULL AND r.scope_type='organization' AND r.workspace_id IS NULL
      AND rp.permission_id=required.permission_id AND rp.scope_type='organization'))
  ) THEN RAISE EXCEPTION 'administrative coverage required' USING ERRCODE='23514'; END IF;
 END LOOP;
END $$;
ALTER FUNCTION governance.assert_subject_continuity(text) OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.assert_subject_continuity(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.assert_subject_continuity(text) TO eaag_s041_identity_cap;

CREATE FUNCTION identity.disable_coordinated(p_id text,p_type text,p_version bigint) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'serializable coordination required' USING ERRCODE='42501';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_id,405));
 PERFORM governance.lock_subject_organizations(p_id);
 UPDATE identity.principals SET status='disabled',version=version+1
  WHERE principal_id=p_id AND principal_type=p_type AND status='active' AND version=p_version;
 IF NOT FOUND THEN RAISE EXCEPTION 'principal conflict' USING ERRCODE='40001'; END IF;
 UPDATE identity.sessions SET revoked=true WHERE principal_id=p_id;
 PERFORM governance.assert_subject_continuity(p_id);
END $$;
ALTER FUNCTION identity.disable_coordinated(text,text,bigint) OWNER TO eaag_s041_identity_cap;
REVOKE ALL ON FUNCTION identity.disable_coordinated(text,text,bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION identity.disable_coordinated(text,text,bigint) TO eaag_s041_coordination;

CREATE FUNCTION identity.managed_disable_guard() RETURNS trigger
 LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.status IS DISTINCT FROM OLD.status AND current_user<>'eaag_s041_identity_cap'
  AND governance.subject_is_managed(OLD.principal_id) THEN
  RAISE EXCEPTION 'coordinated Identity path required' USING ERRCODE='42501';
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION identity.managed_disable_guard() FROM PUBLIC;
CREATE TRIGGER managed_principal_guard BEFORE UPDATE ON identity.principals
 FOR EACH ROW EXECUTE FUNCTION identity.managed_disable_guard();

CREATE FUNCTION governance.coordinated_writer_guard() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE org text; actual_principal boolean:=false; managed boolean;
BEGIN
 IF TG_OP='DELETE' THEN org:=OLD.organization_id; ELSE org:=NEW.organization_id; END IF;
 SELECT EXISTS(SELECT 1 FROM governance.administrative_coverage c
  WHERE c.organization_id=org AND c.coordinated) INTO managed;
 IF TG_TABLE_NAME='administrative_coverage' AND TG_OP='INSERT' THEN
  NEW.coordinated:=(session_user='eaag_s041_coordination');
  managed:=managed OR NEW.coordinated;
 END IF;
 IF TG_TABLE_NAME IN ('organization_memberships','workspace_memberships') AND TG_OP='INSERT' THEN
  SELECT EXISTS(SELECT 1 FROM identity.principal_eligibility(NEW.principal_id)) INTO actual_principal;
  IF session_user='eaag_s041_coordination' AND NOT EXISTS(
   SELECT 1 FROM identity.principal_eligibility(NEW.principal_id) p WHERE p.status='active') THEN
   RAISE EXCEPTION 'eligible principal required' USING ERRCODE='23514';
  END IF;
 END IF;
 IF (managed OR actual_principal) AND session_user NOT IN ('eaag_s041_coordination','eaag_s02_migrator','eaag_s02_admin') THEN
  RAISE EXCEPTION 'coordinated writer required' USING ERRCODE='42501';
 END IF;
 IF session_user='eaag_s041_coordination' AND current_setting('transaction_isolation')<>'serializable' THEN
  RAISE EXCEPTION 'serializable coordination required' USING ERRCODE='42501';
 END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END $$;
ALTER FUNCTION governance.coordinated_writer_guard() OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.coordinated_writer_guard() FROM PUBLIC;
CREATE TRIGGER coordinated_writer BEFORE INSERT OR UPDATE ON organization.organization_memberships
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();
CREATE TRIGGER coordinated_writer BEFORE INSERT OR UPDATE ON organization.workspace_memberships
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();
CREATE TRIGGER coordinated_writer BEFORE INSERT OR UPDATE ON governance.roles
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();
CREATE TRIGGER coordinated_writer BEFORE INSERT OR UPDATE OR DELETE ON governance.role_permissions
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();
CREATE TRIGGER coordinated_writer BEFORE INSERT OR UPDATE ON governance.assignments
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();
CREATE TRIGGER coordinated_writer BEFORE INSERT ON governance.administrative_coverage
 FOR EACH ROW EXECUTE FUNCTION governance.coordinated_writer_guard();

CREATE FUNCTION organization.managed_lifecycle_guard() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.status IS DISTINCT FROM OLD.status AND EXISTS(SELECT 1 FROM governance.administrative_coverage c
  WHERE c.organization_id=OLD.organization_id AND c.coordinated) THEN
  RAISE EXCEPTION 'managed lifecycle semantics unresolved' USING ERRCODE='42501';
 END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION organization.managed_lifecycle_guard() OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION organization.managed_lifecycle_guard() FROM PUBLIC;
CREATE TRIGGER managed_lifecycle BEFORE UPDATE ON organization.organizations
 FOR EACH ROW EXECUTE FUNCTION organization.managed_lifecycle_guard();
