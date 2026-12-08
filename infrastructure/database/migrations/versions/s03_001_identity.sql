CREATE SCHEMA identity AUTHORIZATION eaag_s02_owner;
REVOKE ALL ON SCHEMA identity FROM PUBLIC;
CREATE TABLE identity.principals (
 principal_id varchar(128) PRIMARY KEY CHECK (organization.valid_identifier(principal_id)),
 principal_type varchar(32) NOT NULL CHECK (principal_type IN
 ('human-user','service-account','external-application','mcp-client','runtime-identity')),
 display_name varchar(512) NOT NULL CHECK (length(display_name)>0),
 status varchar(16) NOT NULL CHECK (status IN ('active','disabled')),
 version bigint NOT NULL CHECK (version>0)
);
CREATE TABLE identity.credentials (
 principal_id varchar(128) PRIMARY KEY REFERENCES identity.principals ON DELETE RESTRICT,
 verifier varchar(512) NOT NULL CHECK (left(verifier,10) = '$argon2id$'),
 version bigint NOT NULL CHECK (version>0), revoked boolean NOT NULL DEFAULT false
);
CREATE TABLE identity.external_bindings (
 issuer varchar(512) NOT NULL CHECK (length(issuer)>0),
 subject varchar(512) NOT NULL CHECK (length(subject)>0),
 principal_id varchar(128) NOT NULL REFERENCES identity.principals ON DELETE RESTRICT,
 PRIMARY KEY(issuer,subject)
);
CREATE TABLE identity.sessions (
 digest char(64) PRIMARY KEY CHECK (digest ~ '^[0-9a-f]{64}$'),
 session_id varchar(128) NOT NULL UNIQUE CHECK (organization.valid_identifier(session_id)),
 principal_id varchar(128) NOT NULL REFERENCES identity.principals ON DELETE RESTRICT,
 credential_version bigint NOT NULL CHECK (credential_version>0),
 issuer varchar(512) NOT NULL, audience varchar(128) NOT NULL CHECK (audience='eaag-isolated'),
 issued_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 idle_expires_at timestamptz NOT NULL,
 revoked boolean NOT NULL DEFAULT false,
 CHECK (isfinite(issued_at) AND isfinite(expires_at) AND expires_at>issued_at
  AND idle_expires_at>issued_at AND idle_expires_at<=expires_at)
);
CREATE INDEX session_principal_idx ON identity.sessions(principal_id);
CREATE TABLE identity.installation (
 singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
 initialized boolean NOT NULL DEFAULT false,
 principal_id varchar(128) REFERENCES identity.principals ON DELETE RESTRICT,
 CHECK (initialized = (principal_id IS NOT NULL))
);
INSERT INTO identity.installation(singleton) VALUES (true);
CREATE TABLE identity.capabilities (
 digest char(64) PRIMARY KEY CHECK (digest ~ '^[0-9a-f]{64}$'),
 kind varchar(16) NOT NULL CHECK (kind IN ('bootstrap','recovery')),
 target varchar(128) REFERENCES identity.principals ON DELETE RESTRICT,
 expires_at timestamptz NOT NULL CHECK (isfinite(expires_at)),
 consumed boolean NOT NULL DEFAULT false, revoked boolean NOT NULL DEFAULT false,
 CHECK ((kind='bootstrap' AND target IS NULL) OR (kind='recovery' AND target IS NOT NULL))
);
CREATE TABLE identity.throttles (
 bucket varchar(256) PRIMARY KEY, window_start timestamptz NOT NULL,
 attempts integer NOT NULL CHECK (attempts>0)
);
CREATE FUNCTION identity.immutable_principal() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.principal_id IS DISTINCT FROM OLD.principal_id
  OR NEW.principal_type IS DISTINCT FROM OLD.principal_type OR NEW.version<>OLD.version+1 THEN
  RAISE EXCEPTION 'invalid principal transition' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER principal_transition BEFORE UPDATE ON identity.principals
 FOR EACH ROW EXECUTE FUNCTION identity.immutable_principal();
CREATE FUNCTION identity.bootstrap_closed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.initialized AND NEW IS DISTINCT FROM OLD THEN
  RAISE EXCEPTION 'bootstrap permanently closed' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER installation_transition BEFORE UPDATE ON identity.installation
 FOR EACH ROW EXECUTE FUNCTION identity.bootstrap_closed();
ALTER TABLE identity.principals OWNER TO eaag_s02_owner;
ALTER TABLE identity.credentials OWNER TO eaag_s02_owner;
ALTER TABLE identity.external_bindings OWNER TO eaag_s02_owner;
ALTER TABLE identity.sessions OWNER TO eaag_s02_owner;
ALTER TABLE identity.installation OWNER TO eaag_s02_owner;
ALTER TABLE identity.capabilities OWNER TO eaag_s02_owner;
ALTER TABLE identity.throttles OWNER TO eaag_s02_owner;
REVOKE ALL ON ALL TABLES IN SCHEMA identity FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA identity FROM PUBLIC;
-- Restricted test-login provisioning/grants are separate from schema migration.
