"""Static ACC-01 packaging, capability and target-boundary guards.

No Docker, PostgreSQL, migration, runtime, build or dependency action occurs here.
"""

import hashlib
import json
import re
import unittest
from pathlib import Path

from eaag_control_plane.acc01_postgresql import create_demo_postgresql_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.acc01_management import TrustedManagementIssuer
from eaag_persistence.acc01_target import (
    DEMO_DATABASE, DEMO_MARKER, DEMO_PORT, DEMO_REVISION, DemoTargetVerifier,
)
from eaag_persistence.fp005_target import FP005TargetVerifier
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENT = ROOT / "deployments/local/acc01"
SQL = DEPLOYMENT / "migrations/acc01_001_runtime_reads.sql"


class DemoSourceContract(unittest.TestCase):
    def test_application_image_uses_linux_locks_allowlist_and_nonroot(self):
        source = (DEPLOYMENT / "Dockerfile").read_text("utf-8")
        instructions = [line.strip() for line in source.splitlines() if line.startswith("COPY ")]
        self.assertNotIn("COPY . .", instructions)
        self.assertNotIn("COPY . /opt/nexus", instructions)
        self.assertTrue(all(".slice02" not in line and "runtime.json" not in line
                            and ".env" not in line for line in instructions))
        self.assertIn("USER 10001:10001", source)
        self.assertIn("requirements-acc01-linux.lock", source)
        self.assertIn("requirements-acc01-migrations-linux.lock", source)
        self.assertNotIn("requirements-fp004-postgresql.lock", source)
        self.assertNotIn("requirements-fp002.lock", source)
        self.assertIn("--require-hashes", source)
        self.assertIn("--only-binary=:all:", source)
        self.assertIn("FROM ${NEXUS_NODE_IMAGE} AS console", source)
        self.assertIn("AS runtime", source)
        self.assertIn("AS migrator", source)
        ignore = (ROOT / ".dockerignore").read_text("utf-8")
        for excluded in (".git", ".slice02-test", "resources", "tests", "docs", "scripts/*"):
            self.assertIn(excluded, ignore)
        self.assertIn("!scripts/acc01_migrate.py", ignore)
        self.assertIn("!scripts/fp005_migration_adapter.py", ignore)

    def test_compose_default_is_durable_no_automatic_migration_and_loopback(self):
        source = (DEPLOYMENT / "compose.yaml").read_text("utf-8")
        self.assertIn("network_mode: host", source)
        self.assertIn("listen_addresses=127.0.0.1", source)
        self.assertIn("postgres_data:/var/lib/postgresql/data", source)
        self.assertNotIn("privileged: true", source)
        self.assertNotIn("container_name:", source)
        self.assertNotIn("alembic upgrade", source)
        self.assertNotIn("POSTGRES_PASSWORD:", source)
        self.assertNotIn("memory-demo", source)
        self.assertNotIn("postgresql-prerequisite", source)
        self.assertIn("profiles: [migrate]", source)
        self.assertIn("profiles: [bootstrap]", source)
        self.assertIn("NEXUS_POSTGRES_IMAGE", source)
        self.assertIn("127.0.0.1:8765/api/v1/health/ready", source)
        self.assertNotIn("0.0.0.0", source)

    def test_deployment_is_not_marketed_as_production_ready(self):
        text = (DEPLOYMENT / "README.md").read_text("utf-8")
        self.assertIn("NOT production-approved", text)
        self.assertIn("Owner", text)
        self.assertIn("Persistent", text)


class CapabilityAndTargetGuards(unittest.TestCase):
    def test_sql_projection_is_owned_and_no_runtime_table_or_public_grant(self):
        source = SQL.read_text("utf-8")
        self.assertEqual(source.count("SECURITY DEFINER"), 6)
        self.assertIn("IF session_user<>'eaag_s03_identity'", source)
        self.assertIn("OR current_setting('transaction_isolation')<>'read committed'", source)
        self.assertIn("LOCK TABLE identity.principals", source)
        self.assertIn("LOCK TABLE organization.organizations", source)
        self.assertIn("LOCK TABLE governance.roles", source)
        self.assertIn("GRANT EXECUTE ON FUNCTION organization.acc01_read_lock() TO eaag_s03_identity", source)
        self.assertIn("REVOKE ALL ON FUNCTION", source)
        self.assertNotIn("GRANT ALL", source)
        self.assertNotIn("SET ROLE", source)
        self.assertNotIn("BYPASSRLS", source)
        self.assertNotRegex(source, r"GRANT\s+(SELECT|INSERT|UPDATE|DELETE|ALL)[^;]*\bTO\s+eaag_s03_identity")
        self.assertNotRegex(source, r"GRANT\s+USAGE\s+ON\s+SCHEMA[^;]*\bTO\s+eaag_s03_identity")
        self.assertIn("ALTER FUNCTION organization.acc01_organization", source)

    def test_manifest_hashes_match_sources_and_historical_chain_is_not_extended(self):
        manifest = json.loads((DEPLOYMENT / "migration-sources.json").read_text("utf-8"))
        self.assertEqual(manifest["profile"], "acc01-demo-v1")
        self.assertEqual(len(manifest["files"]), 27)
        for row in manifest["files"]:
            path = ROOT / row["path"]
            self.assertTrue(path.is_file(), row["path"])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row["sha256"])
        self.assertFalse(any("acc01" in p.name for p in (ROOT / "infrastructure/database/migrations/versions").glob("*")))

    def test_composer_demo_rejects_wrong_endpoint_before_connection(self):
        verifier = DemoTargetVerifier(DEMO_PORT, DEMO_REVISION, "acc01-" + "a" * 32, "999")
        self.assertEqual(verifier.database, DEMO_DATABASE)
        self.assertEqual(verifier.marker, DEMO_MARKER)
        bad = URL.create("postgresql+psycopg", username="eaag_s03_identity",
                         password="not-used", host="127.0.0.1", port=55485, database="wrong")
        with self.assertRaises(AuthorizationDenied):
            bad_verifier = DemoTargetVerifier(DEMO_PORT, DEMO_REVISION, "acc01-" + "a" * 32, "999")
            bad_verifier.require_endpoint(bad)
        with self.assertRaises(InvalidValue):
            DemoTargetVerifier(DEMO_PORT, DEMO_REVISION, "acc01-short", "999")
        with self.assertRaises(InvalidValue):
            DemoTargetVerifier(DEMO_PORT, DEMO_REVISION, "acc01-" + "a" * 32, "7720300443366457382")
        self.assertIsInstance(FP005TargetVerifier(55485), FP005TargetVerifier)

    def test_trusted_issuer_requires_distinct_named_binding(self):
        operator = PrincipalReference("operator", PrincipalType.HUMAN_USER)
        admin = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        with self.assertRaises(InvalidValue):
            TrustedManagementIssuer(object(), operator=operator, initial_administrator=operator)
        issuer = TrustedManagementIssuer(object(), operator=operator, initial_administrator=admin)
        self.assertEqual(issuer.operator, operator)
        with self.assertRaises(AuthorizationDenied):
            issuer.issue(object())

    def test_demo_composition_rejects_non_human_or_equal_principals_before_engine(self):
        config = RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT)
        url = URL.create("postgresql+psycopg", username="eaag_s03_identity", password="not-used",
                         host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE)
        mgmt = URL.create("postgresql+psycopg", username="eaag_fp005_management", password="not-used",
                          host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE)
        oper = URL.create("postgresql+psycopg", username="eaag_fp005_operator", password="not-used",
                          host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE)
        admin = PrincipalReference("admin", PrincipalType.HUMAN_USER)
        operator = PrincipalReference("operator", PrincipalType.HUMAN_USER)
        with self.assertRaises(InvalidValue):
            create_demo_postgresql_app(
                config, identity_url=url, management_url=mgmt, operator_url=oper,
                task_id="acc01-" + "a" * 32, cluster_id="123", operator=admin,
                initial_administrator=admin,
            )
        with self.assertRaises(InvalidValue):
            create_demo_postgresql_app(
                config, identity_url=url, management_url=mgmt, operator_url=oper,
                task_id="acc01-" + "a" * 32, cluster_id="123",
                operator=PrincipalReference("operator", PrincipalType.RUNTIME_IDENTITY),
                initial_administrator=admin,
            )
        self.assertIsInstance(operator, PrincipalReference)

    def test_durable_runtime_and_validation_workflow_sources_are_explicit(self):
        runtime = (ROOT / "apps/control-plane/src/eaag_control_plane/acc01_runtime.py").read_text("utf-8")
        self.assertIn("operator_channel()", runtime)
        self.assertIn("service.bootstrap(", runtime)
        self.assertIn("operator_principal = Principal(", runtime)
        self.assertIn("service.create_local(", runtime)
        self.assertNotIn("service.create_local(issuer_operator", runtime)
        self.assertIn("getpass.getpass", runtime)
        self.assertIn("ProductConsole", runtime)
        self.assertNotIn("MemoryManagementStore", runtime)
        self.assertIn("if not initialized:", runtime)
        validation = (ROOT / "scripts/acc01-owner-validation.ps1").read_text("utf-8")
        for token in (
            "'SourceContracts'", "'MemoryHTTP'", "'Console'", "'Fresh'",
            "'DurableHTTP'", "'Restart'", "'All'", "acc01_attest_target.py",
            "acc01_durable_probe.py", "outage-fail-closed", "NEXUS_DEMO_CLUSTER_ID",
            "candidateDeltaSha256",
        ):
            self.assertIn(token, validation)
        self.assertIn("Assert-PortFree 8765", validation)
        self.assertIn("Assert-PortFree 55489", validation)
        self.assertIn("Fresh empty external evidence directory required", validation)
        self.assertNotIn("down -v", validation)
        self.assertNotIn("Remove-Item -Recurse", validation)

    def test_acc01_frontend_uses_existing_supported_form_control(self):
        shared_index = (ROOT / "packages/shared-ui/src/index.ts").read_text("utf-8")
        exported: set[str] = set()
        for block in re.findall(
            r'export\s*\{([^}]+)\}\s*from\s*["\'][^"\']+["\']', shared_index, re.S,
        ):
            for item in block.split(","):
                name = item.strip()
                if not name or name.startswith("type "):
                    continue
                exported.add(name.split(" as ")[-1].strip())
        self.assertIn("Input", exported)

        input_source = (ROOT / "packages/shared-ui/src/components/input.tsx").read_text("utf-8")
        self.assertIn(
            'React.forwardRef<HTMLInputElement, React.ComponentProps<"input">>',
            input_source,
        )
        self.assertIn("ref={ref}", input_source)
        self.assertIn("{...props}", input_source)
        self.assertIn("border-border-control", input_source)
        self.assertIn('Input.displayName = "Input"', input_source)
        self.assertIn("export { Input }", input_source)

        page = (ROOT / "apps/web-console/src/features/organizations/OrganizationsPage.tsx").read_text("utf-8")
        import_blocks = re.findall(
            r'import\s*\{([^}]+)\}\s*from\s*"@eaag/shared-ui"', page, re.S,
        )
        self.assertTrue(import_blocks)
        requested = {
            item.strip().split(" as ")[0].strip()
            for block in import_blocks for item in block.split(",")
            if item.strip() and not item.strip().startswith("type ")
        }
        self.assertIn("Input", requested)
        self.assertLessEqual(requested, exported)
        self.assertIn("type ChangeEvent", page)
        self.assertIn("ChangeEvent<HTMLInputElement>", page)
        self.assertRegex(page, r"<Input\b")
        self.assertRegex(page, r"<Input[^>]*maxLength=\{128\}")
        self.assertNotIn("<input ", page)
        test_source = (ROOT / "apps/web-console/src/features/organizations/acc01-management.test.tsx").read_text("utf-8")
        self.assertIn('findByRole("textbox", { name: "Search permitted resources" })', test_source)

    def test_migrator_and_probe_have_no_owner_reset_or_secret_argv(self):
        migrate = (ROOT / "scripts/acc01_migrate.py").read_text("utf-8")
        self.assertIn("Fresh empty task-owned database required", migrate)
        self.assertIn("verify_historical_sources(ROOT)", migrate)
        self.assertIn("CONFIRM = \"INSTALL-FRESH-ACC01-TASK-OWNED-DEMO\"", migrate)
        self.assertNotIn("DROP DATABASE", migrate)
        self.assertNotIn("down -v", migrate)
        self.assertNotIn("--password", migrate)
        self.assertNotIn("memory_management", migrate.lower())
        probe = (ROOT / "scripts/acc01_durable_probe.py").read_text("utf-8")
        self.assertIn("getpass.getpass", probe)
        self.assertIn("DURABLE_HTTP_JOURNEY_VERIFIED", probe)
        self.assertIn("expect(status, 401, \"revoked session denial\")", probe)
        self.assertIn("expect(status, 409, \"stale revision conflict\")", probe)
        self.assertIn("DURABLE_OUTAGE_FAIL_CLOSED_VERIFIED", probe)
        self.assertNotIn("localhost", probe)
        self.assertNotIn("0.0.0.0", probe)
        self.assertNotRegex(probe, r"NEXUS_DEMO_.*PASSWORD|password=.*argv")
