GRANT USAGE ON SCHEMA organization,governance TO eaag_s04_access;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s04_access;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA governance TO eaag_s04_access;
GRANT SELECT,INSERT,UPDATE ON organization.organization_memberships,
 organization.workspace_memberships,
 governance.roles,governance.assignments TO eaag_s04_access;
GRANT SELECT,INSERT,DELETE ON governance.role_permissions TO eaag_s04_access;
GRANT SELECT,INSERT ON governance.administrative_coverage TO eaag_s04_access;
GRANT SELECT ON governance.permissions TO eaag_s04_access;
CREATE SCHEMA IF NOT EXISTS s04_test;
REVOKE ALL ON SCHEMA s04_test FROM PUBLIC;
CREATE TABLE IF NOT EXISTS s04_test.audit_intents(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 organization_id varchar(128) NOT NULL,action varchar(128) NOT NULL,actor varchar(128) NOT NULL);
GRANT USAGE ON SCHEMA s04_test TO eaag_s04_access;
GRANT INSERT ON s04_test.audit_intents TO eaag_s04_access;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA s04_test TO eaag_s04_access;
