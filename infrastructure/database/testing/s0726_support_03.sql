CREATE SCHEMA IF NOT EXISTS s03_test;
GRANT USAGE ON SCHEMA identity TO eaag_s03_identity;
GRANT SELECT, INSERT, UPDATE ON identity.principals,identity.credentials,identity.external_bindings,
 identity.sessions,identity.capabilities,identity.throttles TO eaag_s03_identity;
GRANT SELECT, UPDATE ON identity.installation TO eaag_s03_identity;
GRANT USAGE ON SCHEMA organization TO eaag_s03_identity;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s03_identity;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA identity TO eaag_s03_identity;
REVOKE ALL ON SCHEMA s03_test FROM PUBLIC;
CREATE TABLE IF NOT EXISTS s03_test.authentication_evidence (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 action varchar(128) NOT NULL, outcome varchar(16) NOT NULL CHECK(outcome IN ('allowed','denied')),
 principal_id varchar(128)
);
CREATE TABLE IF NOT EXISTS s03_test.initial_grant_evidence (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 principal_id varchar(128) NOT NULL UNIQUE
);
REVOKE ALL ON ALL TABLES IN SCHEMA s03_test FROM PUBLIC;
GRANT USAGE ON SCHEMA s03_test TO eaag_s03_identity;
GRANT INSERT ON ALL TABLES IN SCHEMA s03_test TO eaag_s03_identity;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA s03_test TO eaag_s03_identity;
