"""Owner-only isolated R02 execution. No protected operations on import."""
import argparse
import json
import secrets
import sys
import os
from pathlib import Path

from sqlalchemy import URL, text
from sqlalchemy.exc import InterfaceError, OperationalError

from acc01_migrate import _engine, _install_schema, _verified_sources, read_secret
from acc01_org_ux_r02_upgrade import SOURCE, envelope, snapshot, sources
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from isolated_r02_suite import (
    QUERY, WRITER, denied, fixture, parameters, projection, provision_capability, revoke,
)
from isolated_validation import (
    STATES, advance, attest, candidate_identity, persist, plan, require, require_sealed,
    validate_plan, verify_runtime,
)
from isolated_validation_docker import bind_existing, cleanup, create, failure_reason, verify_all
from isolated_validation_legacy import LEGACY_MODE, attest_legacy, legacy_identity, observe_legacy
from isolated_r02_security import verify_security
from isolated_validation_diagnostics import Diagnostics
from isolated_validation_observation import (
    FAILED_CANDIDATE, FAILED_CLUSTER, FAILED_RUN, observe,
)

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ROLES = ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator")


class Run:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.path = self.directory / "ownership.json"
        require(self.directory.is_dir() and not self.directory.is_symlink(), "run-directory")
        require(not self.path.is_symlink(), "ownership-path")
        self.value = validate_plan(json.loads(self.path.read_text("utf-8")))
        require(self.directory.name == self.value["runId"], "run-directory-identity")
        self.credentials = self.directory / "credentials"
        require(not self.credentials.is_symlink(), "credential-directory")
        require(self.credentials.is_dir() or (
            not self.credentials.exists() and (self.directory / "cleanup-journal.json").is_file()),
            "credential-directory")
        self.diagnostics = Diagnostics()

    @property
    def step(self):
        return self.diagnostics.operation

    @step.setter
    def step(self, operation):
        self.diagnostics.step(operation)

    def save(self):
        persist(self.path, self.value)

    def set_step(self, step):
        self.step = step

    def advance(self, state):
        advance(self.value, state, {"passed": True})
        self.save()

    def engine(self, role):
        require(role in (*RUNTIME_ROLES, WRITER, "nexus_validation_owner"), "connection-role")
        verify_all(self.value)
        name = "bootstrap" if role == "nexus_validation_owner" else role
        require(not (self.credentials / name).is_symlink(), "credential-file")
        password = read_secret(self.credentials / name)
        return _engine(URL.create(
            "postgresql+psycopg", username=role, password=password, host="127.0.0.1",
            port=self.value["port"], database=self.value["database"]))

    def owner(self, connection, *, fresh=False):
        verify_all(self.value)
        if not fresh:
            return observe(connection, self.value)["clusterId"]
        row = connection.exec_driver_sql("""
            SELECT current_database(),session_user,current_user,
              current_setting('server_version_num')::integer,
              (SELECT system_identifier::text FROM pg_control_system()),
              shobj_description(oid,'pg_database')
            FROM pg_database WHERE datname=current_database()
        """).one()
        observed = dict(
            database=row[0], sessionUser=row[1], currentUser=row[2], serverVersion=row[3],
            clusterId=row[4], marker=row[5], host="127.0.0.1", port=self.value["port"],
        )
        cluster = attest(self.value, observed, fresh=fresh)
        if not fresh:
            require(connection.exec_driver_sql(
                "SELECT task_id,cluster_id FROM acc01_target.installation"
            ).all() == [(self.value["runId"], cluster)], "installation-attestation")
        return cluster

    def runtime(self, connection):
        verify_all(self.value)
        require(connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.attestation()"
        ).all() == [(self.value["runId"], self.value["clusterId"])], "runtime-target")
        row = connection.exec_driver_sql("""
            SELECT session_user,current_user,rolsuper,rolbypassrls,rolinherit,
              rolcreaterole,rolcreatedb,rolreplication,
              EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid),
              has_table_privilege(current_user,'organization.organization_memberships','SELECT')
               OR has_table_privilege(current_user,'governance.assignments','UPDATE')
            FROM pg_roles r WHERE rolname=current_user
        """).one()
        verify_runtime(dict(zip((
            "sessionUser", "currentUser", "superuser", "bypassRls", "inherit", "createRole",
            "createDb", "replication", "memberships", "tenantTableAccess",
        ), row), fixturePrivileges=row[8]))

    def writer(self, connection):
        verify_all(self.value)
        row = connection.exec_driver_sql(
            "SELECT session_user,current_user,rolsuper,rolbypassrls,rolinherit,"
            "EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid),"
            "current_setting('transaction_isolation') FROM pg_roles r WHERE rolname=current_user"
        ).one()
        require(tuple(row) == (WRITER, WRITER, False, False, False, False, "serializable"),
                "fixture-writer-envelope")
        require(connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.attestation()"
        ).all() == [(self.value["runId"], self.value["clusterId"])], "fixture-writer-target")

    def new_fixture(self):
        self.step = "fixture-connection-acquire"
        engine = self.engine(WRITER).execution_options(isolation_level="SERIALIZABLE")
        try:
            with self.diagnostics.begin(engine, "fixture") as connection:
                self.step = "fixture-writer-attestation"
                self.writer(connection)
                result = fixture(connection, self.value["runId"], self.set_step)
                self.writer(connection)
            return result
        finally:
            self.diagnostics.dispose(engine)

    def execute(self):
        require(self.value["state"] == STATES[0], "run-not-fresh")
        require(candidate_identity(ROOT) == self.value["candidateSha256"], "candidate-changed")
        self.step = "environment-create"
        create(self.value, self.credentials)
        self.advance(STATES[1])
        self.step = "target-connection-acquire"
        engine = self.engine("nexus_validation_owner")
        try:
            self.step = "target-attestation"
            with self.diagnostics.connection(engine) as connection:
                cluster = self.owner(connection, fresh=True)
            self.value["clusterId"] = cluster
            self.advance(STATES[2])
            self.step = "predecessor-install"
            with self.diagnostics.begin(engine, "predecessor") as connection:
                # The canonical installer proves strict schema/role emptiness.
                self.step = "predecessor-docker-reverification"
                verify_all(self.value)
                # Repeat the positive SQL observation on this write connection;
                # observation on a previously closed connection is insufficient.
                self.step = "predecessor-write-connection-attestation"
                row = connection.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user,"
                    "(SELECT system_identifier::text FROM pg_control_system())"
                ).one()
                require(tuple(row) == (self.value["database"], "nexus_validation_owner",
                        "nexus_validation_owner", cluster), "predecessor-write-target")
                self.step = "predecessor-source-verification"
                verified = _verified_sources()
                self.step = "predecessor-credential-composition"
                credentials = {role: read_secret(self.credentials / role) for role in RUNTIME_ROLES}
                _install_schema(
                    connection, database=self.value["database"], marker=self.value["marker"],
                    task_id=self.value["runId"], cluster_id=cluster,
                    credentials=credentials, verified=verified, diagnostic=self.set_step,
                )
                self.step = "predecessor-post-install-target"
                self.owner(connection)
                self.step = "predecessor-coordination-capability"
                provision_capability(connection, read_secret(self.credentials / WRITER),
                                     self.value["runId"])
                self.step = "predecessor-coordination-attestation-grants"
                connection.exec_driver_sql(
                    "GRANT USAGE ON SCHEMA acc01_target TO eaag_s041_coordination;"
                    "GRANT EXECUTE ON FUNCTION acc01_target.attestation() TO eaag_s041_coordination"
                )
            self.step = "predecessor-committed-observation"
            with self.diagnostics.connection(engine) as connection:
                self.owner(connection)
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_004"], "predecessor-revision")
            self.value["schemaInstalled"] = True
            self.advance(STATES[3])
            self.step = "fixture-lifecycle"
            primary = self.new_fixture()
            revocations = [self.new_fixture() for _ in range(3)]
            self.advance(STATES[4])
            self.step = "migration"
            self.step = "migration-source-verification"
            digest = sources()
            with self.diagnostics.begin(engine, "migration") as connection:
                self.step = "migration-predecessor-verification"
                self.owner(connection)
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_004"], "migration-replay")
                self.step = "migration-preservation-before"
                before = snapshot(connection)
                self.step = "migration-acc01-005"
                connection.exec_driver_sql((ROOT / SOURCE).read_text("utf-8"))
                self.step = "migration-ledger-transition"
                require(connection.exec_driver_sql(
                    "UPDATE s02_migrations.alembic_version SET version_num='acc01_005'"
                    " WHERE version_num='acc01_004'"
                ).rowcount == 1, "migration-ledger")
                self.step = "migration-security-envelope"
                verify_security(connection)
                self.step = "migration-preservation-after"
                require(snapshot(connection) == before, "data-preservation")
            self.step = "migration-committed-observation"
            with self.diagnostics.connection(engine) as connection:
                self.owner(connection)
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_005"], "committed-revision")
                verify_security(connection)
            self.value["migrationSha256"] = digest
            self.advance(STATES[5])
            self.step = "runtime-projection"
            runtime = self.engine("eaag_s03_identity")
            try:
                with self.diagnostics.begin(runtime, "runtime-projection") as connection:
                    self.step = "runtime-identity-verification"
                    self.runtime(connection)
                    result = projection(connection, primary, self.set_step)
                for index, scenario in enumerate(revocations):
                    self.step = ("assignment-revocation", "membership-revocation",
                                 "session-revocation")[index]
                    # Demonstrate authorization before each independently committed mutation.
                    with self.diagnostics.begin(runtime, "revocation-before") as connection:
                        self.step = "revocation-precondition"
                        self.runtime(connection)
                        connection.execute(QUERY, parameters(scenario)).scalar_one()
                    writer = self.engine(WRITER).execution_options(isolation_level="SERIALIZABLE")
                    try:
                        with self.diagnostics.begin(writer, "revocation-write") as connection:
                            self.step = "revocation-writer-attestation"
                            self.writer(connection)
                            self.step = ("assignment-revocation", "membership-revocation",
                                         "session-revocation")[index]
                            revoke(connection, scenario, index)
                    finally:
                        self.diagnostics.dispose(writer)
                    with self.diagnostics.begin(runtime, "revocation-after") as connection:
                        self.step = "revocation-runtime-denial"
                        self.runtime(connection)
                        denied(connection, QUERY, parameters(scenario), "42501")
            finally:
                self.diagnostics.dispose(runtime)
            result.update(
                passed=True, denialCases=8, runtimeIdentity=True, securityEnvelope=True,
                preservation=True, migrationInventory=True, fixtureLifecycle=True, timezoneParity=True)
            result["fixtures"] = {
                "scenarios": 4, "principalsPerScenario": 7,
                "membershipsCreatedWhileEligible": True, "coordinatedDisable": True,
                "syntheticNonLoginCredentials": True,
                "revocations": ["assignment", "membership", "session"],
            }
            result["runtimeProfile"] = {
                "sessionUser": "eaag_s03_identity", "currentUser": "eaag_s03_identity",
                "superuser": False, "bypassRls": False, "memberships": False,
            }
            self.value.update(suite="r02", result=result)
            self.advance(STATES[6])
            self.step = "evidence-seal"
            require(candidate_identity(ROOT) == self.value["candidateSha256"], "candidate-changed")
            self.advance(STATES[7])
            require_sealed(self.value, self.value["candidateSha256"])
            sealed = self.directory / "sealed-evidence.json"
            require(not sealed.exists(), "evidence-exists")
            persist(sealed, self.value)
        finally:
            self.diagnostics.dispose(engine)

    def diagnose(self):
        self.step = "failed-target-candidate-binding"
        require(self.value["runId"] == FAILED_RUN
                and self.value["candidateSha256"] == FAILED_CANDIDATE
                and self.value["clusterId"] == FAILED_CLUSTER, "failed-target-binding")
        self.step = "failed-target-docker-ownership"
        verify_all(self.value)
        engine = self.engine("nexus_validation_owner")
        try:
            self.step = "failed-target-readonly-observation"
            with self.diagnostics.connection(engine) as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                result = observe(connection, self.value)
            print(json.dumps(result, sort_keys=True))
        finally:
            self.diagnostics.dispose(engine)

    def dispose(self, *, legacy=False):
        self.step = "cleanup"
        def reattest():
            engine = self.engine("nexus_validation_owner")
            try:
                with self.diagnostics.connection(engine) as connection:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    self.step = "cleanup-independent-installation-observation"
                    self.owner(connection)
            finally:
                self.diagnostics.dispose(engine)
        if legacy:
            legacy_identity(self.value)
            cleanup(self.value, self.path, lambda: attest_legacy(self.value, self.directory),
                    resource_observer=observe_legacy, mode=LEGACY_MODE)
        else:
            cleanup(self.value, self.path, reattest)
        self.step = "cleanup-result-persistence"
        self.value["cleanup"] = "completed"
        sealed = self.directory / "sealed-evidence.json"
        if sealed.is_file():
            require_sealed(json.loads(sealed.read_text("utf-8")), self.value["candidateSha256"])
            self.value["state"] = STATES[8]
        else:
            self.value["state"] = "VALIDATION_FAILED"
        self.save()
        self.step = "cleanup-credential-disposal"
        names = {"bootstrap", *RUNTIME_ROLES, WRITER}
        if self.credentials.exists():
            remaining = {p.name for p in self.credentials.iterdir()}
            require(remaining <= names, "credential-cleanup-set")
            for name in sorted(remaining):
                path = self.credentials / name
                require(path.is_file() and not path.is_symlink(), "credential-cleanup-file")
            # Exact closed file set only; evidence and parent are retained.
            # Missing known files after interrupted credential disposal are safe.
            for name in sorted(remaining):
                (self.credentials / name).unlink()
            self.credentials.rmdir()
        self.value["credentialsDisposed"] = True
        self.save()

    def recover_ownership(self):
        require(self.value["state"] in ("VALIDATION_CLEANUP_PENDING", "VALIDATION_FAILED",
                                       STATES[0], STATES[1], STATES[2]), "recovery-state")
        original_state = self.value["state"]
        self.value["state"] = STATES[0]
        bind_existing(self.value)
        self.value["state"] = STATES[1]
        engine = self.engine("nexus_validation_owner")
        try:
            with engine.connect() as connection:
                marker = connection.exec_driver_sql(
                    "SELECT shobj_description(oid,'pg_database') "
                    "FROM pg_database WHERE datname=current_database()"
                ).scalar_one()
                if marker is None:
                    old_cluster = self.value["clusterId"]
                    self.value["clusterId"] = None
                    cluster = self.owner(connection, fresh=True)
                    require(old_cluster in (None, cluster), "recovery-cluster")
                    self.value["clusterId"] = cluster
                else:
                    # Previously attested installed targets cannot change identity.
                    require(self.value["clusterId"] is not None, "recovery-missing-cluster")
                    self.owner(connection)
            self.value["state"] = "VALIDATION_CLEANUP_PENDING"
            self.value["recoveredFrom"] = original_state
            self.save()
        finally:
            engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--action", required=True, choices=[
        "plan", "run", "cleanup", "recover", "legacy-recover", "legacy-cleanup", "diagnose",
    ])
    parser.add_argument("--image")
    parser.add_argument("--keep-environment", action="store_true")
    args = parser.parse_args()
    if args.action == "plan":
        # Parent ACL must be established by the Owner PowerShell wrapper first.
        parent = Path(args.directory).resolve()
        require(parent.is_dir() and not parent.is_symlink(), "private-parent")
        value = plan(candidate_identity(ROOT), args.image or "")
        directory = parent / value["runId"]
        directory.mkdir(mode=0o700)
        credentials = directory / "credentials"
        credentials.mkdir(mode=0o700)
        (directory / "compose.env").touch(exist_ok=False)
        for name in ("bootstrap", *RUNTIME_ROLES, WRITER):
            descriptor = os.open(credentials / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                stream.write(secrets.token_urlsafe(48))
        persist(directory / "ownership.json", value)
        print(str(directory))
        return
    run = Run(args.directory)
    try:
        if args.action == "cleanup":
            run.dispose()
        elif args.action == "diagnose":
            run.diagnose()
        elif args.action == "legacy-recover":
            run.step = "legacy-container-local-attestation"
            attest_legacy(run.value, run.directory)
        elif args.action == "legacy-cleanup":
            run.dispose(legacy=True)
        elif args.action == "recover":
            run.recover_ownership()
        else:
            run.execute()
            if not args.keep_environment:
                run.dispose()
    except Exception as error:
        primary = run.diagnostics.capture(error)
        reason = failure_reason(error, run.step)
        if isinstance(error, (InterfaceError, OperationalError)):
            reason = "TARGET_CONNECTIVITY_FAILED"
        run.value["failure"] = {**primary, "reasonCode": reason}
        run.value["secondaryFailures"] = run.diagnostics.secondary
        run.value["transactionOutcomes"] = run.diagnostics.outcomes
        try:
            if args.action != "diagnose":  # Read-only command never rewrites ownership.
                run.value["state"] = "VALIDATION_FAILED"
                run.save()
                run.value["state"] = "VALIDATION_CLEANUP_PENDING"
                run.save()
        except Exception:
            run.diagnostics.secondary.append("failure-evidence-persistence-failed")
        print("Isolated validation failed closed; step=" + primary["step"]
              + "; sqlstate=" + primary["sqlstate"] + "; category=" + primary["category"]
              + "; transaction=" + primary["transaction"] + "; reason=" + reason, file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Isolated validation failed closed; step=entry-contract; "
              "category=PYTHON_CONTRACT_FAILURE", file=sys.stderr)
        raise SystemExit(1) from None
