CREATE SCHEMA s06_test;
CREATE TABLE s06_test.mutations (
    operation_id varchar(128) PRIMARY KEY,
    organization_id varchar(128) NOT NULL,
    value integer NOT NULL CHECK(value>0)
);
REVOKE ALL ON SCHEMA s06_test FROM PUBLIC;
GRANT USAGE ON SCHEMA s06_test TO eaag_s06_audit;
GRANT INSERT,SELECT ON s06_test.mutations TO eaag_s06_audit;
ALTER TABLE s06_test.mutations ENABLE ROW LEVEL SECURITY;
CREATE POLICY fixture_scope ON s06_test.mutations TO eaag_s06_audit
    USING(organization_id=nullif(current_setting('eaag.organization_id',true),''))
    WITH CHECK(organization_id=nullif(current_setting('eaag.organization_id',true),''));
