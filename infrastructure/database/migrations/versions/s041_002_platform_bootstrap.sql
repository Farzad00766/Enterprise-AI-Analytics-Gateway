CREATE TABLE governance.platform_roles (
 role_id varchar(128) PRIMARY KEY CHECK(role_id='candidate-initial-platform'),
 name varchar(512) NOT NULL, scope_type varchar(16) NOT NULL DEFAULT 'platform' CHECK(scope_type='platform'),
 permissions jsonb NOT NULL CHECK(permissions='["organization.create"]'::jsonb),
 version bigint NOT NULL CHECK(version=1)
);
INSERT INTO governance.platform_roles VALUES
 ('candidate-initial-platform','Isolated candidate initial platform role','platform','["organization.create"]',1);
CREATE TABLE governance.initial_platform_assignments (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 assignment_id varchar(128) NOT NULL UNIQUE CHECK(assignment_id='candidate-initial-assignment'),
 principal_id varchar(128) NOT NULL UNIQUE REFERENCES identity.principals(principal_id) ON DELETE RESTRICT,
 principal_type varchar(32) NOT NULL CHECK(principal_type='human-user'),
 role_id varchar(128) NOT NULL REFERENCES governance.platform_roles(role_id),
 scope_type varchar(16) NOT NULL CHECK(scope_type='platform'),
 status varchar(16) NOT NULL CHECK(status='active'),version bigint NOT NULL CHECK(version=1)
);
ALTER TABLE governance.platform_roles OWNER TO eaag_s02_owner;
ALTER TABLE governance.initial_platform_assignments OWNER TO eaag_s02_owner;
REVOKE ALL ON governance.platform_roles,governance.initial_platform_assignments FROM PUBLIC;
GRANT SELECT ON governance.platform_roles,governance.initial_platform_assignments TO eaag_s041_governance_cap;
GRANT INSERT ON governance.initial_platform_assignments TO eaag_s041_governance_cap;
GRANT SELECT(initialized,principal_id) ON identity.installation TO eaag_s041_governance_cap;
GRANT SELECT(principal_id,principal_type,status) ON identity.principals TO eaag_s041_governance_cap;
GRANT SELECT(principal_id,revoked) ON identity.credentials TO eaag_s041_governance_cap;

CREATE FUNCTION governance.initial_platform_role()
 RETURNS TABLE(role_id varchar,name varchar,permissions jsonb,version bigint)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT role_id,name,permissions,version FROM governance.platform_roles
 WHERE role_id='candidate-initial-platform' AND scope_type='platform'
$$;
ALTER FUNCTION governance.initial_platform_role() OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.initial_platform_role() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION governance.initial_platform_role() TO eaag_s03_identity;

CREATE FUNCTION governance.stage_initial_platform_grant(p_id text) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(310016);
 IF EXISTS(SELECT 1 FROM identity.installation WHERE initialized)
  OR NOT EXISTS(SELECT 1 FROM identity.principals
   WHERE principal_id=p_id AND principal_type='human-user' AND status='active')
  OR NOT EXISTS(SELECT 1 FROM identity.credentials WHERE principal_id=p_id AND NOT revoked)
  OR NOT EXISTS(SELECT 1 FROM governance.platform_roles WHERE role_id='candidate-initial-platform'
   AND permissions='["organization.create"]'::jsonb AND scope_type='platform' AND version=1) THEN
  RAISE EXCEPTION 'initial grant unavailable' USING ERRCODE='23514';
 END IF;
 INSERT INTO governance.initial_platform_assignments VALUES
  (true,'candidate-initial-assignment',p_id,'human-user','candidate-initial-platform','platform','active',1);
END $$;
ALTER FUNCTION governance.stage_initial_platform_grant(text) OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.stage_initial_platform_grant(text) FROM PUBLIC;
GRANT USAGE ON SCHEMA governance TO eaag_s03_identity;
GRANT EXECUTE ON FUNCTION governance.stage_initial_platform_grant(text) TO eaag_s03_identity;

-- Actual grant cannot survive rollback or commit without the matching initialized Identity state.
CREATE FUNCTION governance.initial_grant_integrity() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM identity.installation i
  JOIN governance.initial_platform_assignments a ON a.principal_id=i.principal_id
  WHERE i.initialized AND a.singleton) THEN
  RAISE EXCEPTION 'atomic initialized grant required' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;
ALTER FUNCTION governance.initial_grant_integrity() OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.initial_grant_integrity() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER initial_grant_integrity AFTER INSERT ON governance.initial_platform_assignments
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION governance.initial_grant_integrity();

-- No approved platform-admin replacement/recovery workflow exists in this slice.
-- Conservatively block disabling the initial platform subject through either Identity path.
CREATE FUNCTION governance.initial_subject_guard() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.status<>'active' AND EXISTS(SELECT 1 FROM governance.initial_platform_assignments
  WHERE principal_id=OLD.principal_id) THEN
  RAISE EXCEPTION 'platform administrator replacement is unavailable' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
ALTER FUNCTION governance.initial_subject_guard() OWNER TO eaag_s041_governance_cap;
REVOKE ALL ON FUNCTION governance.initial_subject_guard() FROM PUBLIC;
CREATE TRIGGER initial_subject_guard BEFORE UPDATE ON identity.principals
 FOR EACH ROW EXECUTE FUNCTION governance.initial_subject_guard();
