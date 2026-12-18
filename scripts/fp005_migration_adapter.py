"""Verified target-profile-aware adapter for historical FP005 migrations.

Historical migration wrappers remain byte-for-byte unchanged and pinned to the
retained target. This additive adapter proves wrapper equivalence (same original
SQL bytes and hashes, same predecessor ledger, explicit target/schema/role
checks, same transaction/ledger semantics) and executes that original content
against an explicitly verified independent or capacity target. No historical
source is patched, string-replaced or temporarily rewritten.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
AUTHORIZATION_TOKEN = "APPLY-VERIFIED-FP005-MIGRATIONS-001"
RETAINED_CLUSTER = "7720300443366457382"
EXPECTED_IMAGE_DIGEST = (
    "sha256:52d5e34fcf5c882a859c1269963b35bdc7dcc2814ef0a0de6b8b408b2eb09db1"
)
EXPECTED_REPO_DIGEST = (
    "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd"
)
BASE_LEDGER = "s072_001"
TARGET_LEDGER = "fp005_008"
ALLOWED_TARGETS = frozenset({"fp005_007", TARGET_LEDGER})
REQUIRED_ROLES = (
    "eaag_s02_owner", "eaag_s02_migrator", "eaag_s02_runtime", "eaag_s02_platform",
    "eaag_s03_identity", "eaag_s04_access", "eaag_s041_coordination",
    "eaag_s041_identity_cap", "eaag_s041_governance_cap", "eaag_s051_context",
    "eaag_s051_identity_read", "eaag_s051_organization_read",
    "eaag_s051_governance_read", "eaag_s06_audit_writer", "eaag_s06_audit_reader",
    "eaag_s06_audit_delivery", "eaag_s06_audit", "eaag_s06_read",
    "eaag_s06_dispatch", "eaag_fp005_approval_owner", "eaag_fp005_operator",
    "eaag_fp005_management", "eaag_fp005_execution_owner",
)

MIGRATION_INVENTORY = (
    {
        "revision": "fp005_000", "down_revision": "s072_001",
        "kind": "platform_baseline",
        "wrapper": "fp005_000_platform_baseline.py",
        "wrapper_sha256": "3ae4b69039c3b38f444f4dd7662792c0166c02390c60df1139dc702fa640b935",
        "executions": (
            ("fp004_001_platform_identity_audit.py",
             "61de92209ffcbdd2dc175f473458883bd2980531b6d7147c1d9bb8e770acddf8",
             "fp004_001_platform_identity_audit.sql",
             "8d20920df1163605c6e0c630d17cdc5b967cab6e775324d565c63a790405fbc5"),
            ("fp004_002_platform_outbox_integrity.py",
             "9e3065174d95477eecc8b4a19a1dbe1366d059183208262a56ee45d6d4e165df",
             "fp004_002_platform_outbox_integrity.sql",
             "dca33412c092f6cafc7bf974dfc8f9748525857b4762e1a0a37b589dc3ffc693"),
        ),
    },
    {
        "revision": "fp005_001", "down_revision": "fp005_000", "kind": "sql",
        "wrapper": "fp005_001_workspace_lifecycle.py",
        "wrapper_sha256": "a0306098d78823ace980b389fb1fb70bb3d8b344d2b92c25e0972b55213e1feb",
        "sql": "fp005_001_workspace_lifecycle.sql",
        "sql_sha256": "c709f0720fcf32f2171a1ce997628cd32a9d4f0142b3263ba64e1e13f9a167c2",
        "executions": (),
    },
    {
        "revision": "fp005_002", "down_revision": "fp005_001", "kind": "sql",
        "wrapper": "fp005_002_resource_primitives.py",
        "wrapper_sha256": "a64e566d47e29b99a8f9039c3d76792568ea9edeef19415b0bfc91fba941d19d",
        "sql": "fp005_002_resource_primitives.sql",
        "sql_sha256": "42b78296d18334b3e55da068ef793b4430dce700bc42ae02a898011f7d6d236b",
        "executions": (),
    },
    {
        "revision": "fp005_003", "down_revision": "fp005_002", "kind": "sql",
        "wrapper": "fp005_003_initial_administration.py",
        "wrapper_sha256": "80a8411432f043096abe68300bbbbc6f86b919500d9cbcd7cdbd2a2427518eb0",
        "sql": "fp005_003_initial_administration.sql",
        "sql_sha256": "a4818686484e96700f6724d7679b632a7752c8a98ef3db7d32e8ada897a03cf3",
        "executions": (),
    },
    {
        "revision": "fp005_004", "down_revision": "fp005_003", "kind": "sql",
        "wrapper": "fp005_004_management_context.py",
        "wrapper_sha256": "b0be56078d54a073387dd119c6fabacf73593c4ea5d815b8445799510ea78a1d",
        "sql": "fp005_004_management_context.sql",
        "sql_sha256": "18441c382a00b9e3f99735984adbcdf48913699d3736bf299af9beb39f6f1fbb",
        "executions": (),
    },
    {
        "revision": "fp005_005", "down_revision": "fp005_004", "kind": "sql",
        "wrapper": "fp005_005_management_audit.py",
        "wrapper_sha256": "6b114ac47e9a88f93ffb359aeb3633302c9a8b01b0bef7caa3d460629b1854f1",
        "sql": "fp005_005_management_audit.sql",
        "sql_sha256": "9d54c7afd67552fa8c8bbe48f874e123737bc21e1ff73aa9c0b8f53803efbfa2",
        "executions": (),
    },
    {
        "revision": "fp005_006", "down_revision": "fp005_005", "kind": "sql",
        "wrapper": "fp005_006_management_capability.py",
        "wrapper_sha256": "a836574f149cc8db092c4f600ed8944e1a6edd35e129e1206256cde40fd0dd19",
        "sql": "fp005_006_management_capability.sql",
        "sql_sha256": "f335a35063d33919edf53792f6375183e9add91fc7ae1908de07b00c089af7b7",
        "executions": (),
    },
    {
        "revision": "fp005_007", "down_revision": "fp005_006", "kind": "sql",
        "wrapper": "fp005_007_management_execution.py",
        "wrapper_sha256": "7daa017e1512fc23766aab0e2000655c30ffcba1c6db47730e2a227622d10ddb",
        "sql": "fp005_007_management_execution.sql",
        "sql_sha256": "2f24940bd58489e226b9fcdb6bef793820908ef87d4753951be64538c83c0e41",
        "executions": (),
    },
    {
        "revision": TARGET_LEDGER, "down_revision": "fp005_007", "kind": "sql",
        "wrapper": "fp005_008_platform_audit_capacity.py",
        "wrapper_sha256": "914f8bd46e2d495ba40818191b2fbcf480f9dcb68838ead393ec1142f37d0a6a",
        "sql": "fp005_008_platform_audit_capacity.sql",
        "sql_sha256": "a2a0d3bbee44c8e5a20200d626be277722a8116a9281e2233b6fec0a1e0ef799",
        "executions": (),
    },
)


class AdapterError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class TargetProfile:
    name: str
    port: int
    database: str
    marker: str
    provisioner: str
    server_version: int
    container: str
    volume: str
    owner_label: str


def target_from_config(name, config):
    required = (
        "port", "database", "marker", "provisioner", "serverVersion",
        "container", "volume", "ownerLabel", "host",
    )
    if not isinstance(config, dict) or any(key not in config for key in required):
        raise AdapterError("ADAPTER_TARGET_PROFILE_INVALID")
    if config["host"] != "127.0.0.1" or config.get("productionAllowed") is not False:
        raise AdapterError("ADAPTER_TARGET_PROFILE_INVALID")
    if type(config["port"]) is not int or type(config["serverVersion"]) is not int:
        raise AdapterError("ADAPTER_TARGET_PROFILE_INVALID")
    return TargetProfile(
        name=name,
        port=config["port"],
        database=config["database"],
        marker=config["marker"],
        provisioner=config["provisioner"],
        server_version=config["serverVersion"],
        container=config["container"],
        volume=config["volume"],
        owner_label=config["ownerLabel"],
    )


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_historical_sources(root=ROOT):
    versions = Path(root) / "infrastructure/database/migrations/versions"
    verified = []
    for spec in MIGRATION_INVENTORY:
        wrapper = versions / spec["wrapper"]
        if _sha(wrapper) != spec["wrapper_sha256"]:
            raise AdapterError("HISTORICAL_WRAPPER_HASH_MISMATCH:" + spec["revision"])
        entries = [{
            "kind": "wrapper",
            "path": "infrastructure/database/migrations/versions/" + spec["wrapper"],
            "sha256": spec["wrapper_sha256"],
        }]
        if spec["kind"] == "sql":
            sql_path = versions / spec["sql"]
            if _sha(sql_path) != spec["sql_sha256"]:
                raise AdapterError("HISTORICAL_SQL_HASH_MISMATCH:" + spec["revision"])
            entries.append({
                "kind": "sql",
                "path": f"infrastructure/database/migrations/versions/{spec['sql']}",
                "sha256": spec["sql_sha256"],
            })
        else:
            for wrapper_name, wrapper_hash, sql_name, sql_hash in spec["executions"]:
                wrapper_path = versions / wrapper_name
                sql_path = versions / sql_name
                if _sha(wrapper_path) != wrapper_hash:
                    raise AdapterError("HISTORICAL_WRAPPER_HASH_MISMATCH:" + spec["revision"])
                if _sha(sql_path) != sql_hash:
                    raise AdapterError("HISTORICAL_SQL_HASH_MISMATCH:" + spec["revision"])
                entries.extend((
                    {
                        "kind": "included-wrapper",
                        "path": f"infrastructure/database/migrations/versions/{wrapper_name}",
                        "sha256": wrapper_hash,
                    },
                    {
                        "kind": "sql",
                        "path": f"infrastructure/database/migrations/versions/{sql_name}",
                        "sha256": sql_hash,
                    },
                ))
        verified.append({"revision": spec["revision"], "entries": entries})
    return verified


def _verify_attestation(profile, attestation):
    required = (
        "container", "volume", "image", "repoDigest", "loopback", "ownerLabel",
    )
    if not isinstance(attestation, dict) or any(key not in attestation for key in required):
        raise AdapterError("ADAPTER_TARGET_ATTESTATION_REQUIRED")
    if (
        attestation["container"] != profile.container
        or attestation["volume"] != profile.volume
        or attestation["ownerLabel"] != profile.owner_label
        or attestation["image"] != EXPECTED_IMAGE_DIGEST
        or attestation["repoDigest"] != EXPECTED_REPO_DIGEST
        or attestation["loopback"] != f"127.0.0.1:{profile.port}"
    ):
        raise AdapterError("ADAPTER_TARGET_ATTESTATION_MISMATCH")


def _verify_connection(connection, profile, attestation, expected_cluster):
    if not callable(getattr(connection, "exec_driver_sql", None)):
        raise AdapterError("ADAPTER_CONNECTION_UNAVAILABLE")
    if not connection.in_transaction():
        raise AdapterError("ADAPTER_ACTIVE_TRANSACTION_REQUIRED")
    _verify_attestation(profile, attestation)
    if (
        not isinstance(expected_cluster, str) or not expected_cluster.isdigit()
        or (
            (profile.name.endswith("-final-v1") or "capacity" in profile.name)
            and expected_cluster == RETAINED_CLUSTER
        )
    ):
        raise AdapterError("ADAPTER_CLUSTER_IDENTITY_INVALID")
    url = connection.engine.url
    if (
        url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
        or url.port != profile.port or url.database != profile.database
        or url.username != profile.provisioner or url.query
    ):
        raise AdapterError("ADAPTER_ENDPOINT_MISMATCH")
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    )).one()
    if tuple(row) != (
        profile.database, profile.provisioner, profile.provisioner,
        profile.marker, profile.server_version,
    ):
        raise AdapterError("ADAPTER_DATABASE_IDENTITY_MISMATCH")
    cluster = connection.execute(text(
        "SELECT system_identifier::text FROM pg_control_system()"
    )).scalar_one()
    if cluster != expected_cluster:
        raise AdapterError("ADAPTER_CLUSTER_IDENTITY_MISMATCH")
    return cluster


def _verify_base_preconditions(connection, profile):
    placeholders = ",".join(f":role{index}" for index in range(len(REQUIRED_ROLES)))
    parameters = {f"role{index}": role for index, role in enumerate(REQUIRED_ROLES)}
    row = connection.execute(text(
        "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL,"
        "to_regclass('audit.events') IS NOT NULL,"
        "to_regclass('audit.outbox') IS NOT NULL,"
        f"(SELECT count(*) FROM pg_roles WHERE rolname IN ({placeholders}))"
    ), parameters).one()
    if tuple(row) != (True, True, True, len(REQUIRED_ROLES)):
        raise AdapterError("ADAPTER_BASE_PRECONDITION_FAILED")
    if not isinstance(profile.provisioner, str) or not profile.provisioner:
        raise AdapterError("ADAPTER_PROVISIONER_ROLE_INVALID")


def _verify_target_preconditions(connection):
    missing = connection.execute(text(
        "SELECT to_regprocedure('audit.fp004_append_identity("
        "text,text,timestamptz,text,text,text,text,text,text,text,text,text,text)') IS NULL "
        "OR to_regprocedure('audit.fp005_append_management("
        "text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text)')"
        " IS NULL OR to_regprocedure('governance.fp005_append_execution_audit("
        "text,timestamptz,text,text,text,text,text,text,text,text)') IS NULL"
    )).scalar_one()
    if missing is not False:
        raise AdapterError("ADAPTER_TARGET_PRECONDITION_FAILED")


def _postconditions(connection):
    row = connection.execute(text(
        "SELECT "
        "to_regclass('audit.platform_chain_state') IS NOT NULL,"
        "to_regprocedure('audit.fp005_platform_history_bound()') IS NOT NULL,"
        "to_regprocedure('audit.fp005_platform_history_page(bigint,integer,bigint)') IS NOT NULL,"
        "to_regprocedure('audit.fp005_platform_chain_lock()') IS NOT NULL,"
        "to_regprocedure('audit.fp005_platform_chain_advance(bigint,text,text)') IS NOT NULL,"
        "NOT has_function_privilege('eaag_s03_identity',"
        "'audit.fp004_platform_history()','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'audit.fp005_platform_history_page(bigint,integer,bigint)','EXECUTE'),"
        "has_function_privilege('eaag_fp005_execution_owner',"
        "'audit.fp005_platform_chain_advance(bigint,text,text)','EXECUTE')"
    )).one()
    if tuple(row) != (True, True, True, True, True, True, True, True):
        raise AdapterError("ADAPTER_TARGET_POSTCONDITION_FAILED")
    state = connection.execute(text(
        "SELECT s.head_sequence IS NOT DISTINCT FROM e.sequence "
        "AND s.head_digest IS NOT DISTINCT FROM e.integrity_digest "
        "FROM audit.platform_chain_state s LEFT JOIN LATERAL ("
        "SELECT e1.sequence,e1.integrity_digest FROM audit.events e1 "
        "WHERE e1.scope_type='platform' AND e1.organization_id IS NULL "
        "AND e1.workspace_id IS NULL ORDER BY e1.sequence DESC LIMIT 1"
        ") e ON true WHERE s.singleton"
    )).scalar_one()
    if state is not True:
        raise AdapterError("ADAPTER_CHAIN_STATE_POSTCONDITION_FAILED")


def apply_chain(
    connection, *, profile_name, config, attestation, expected_cluster_id,
    retained_cluster_id=RETAINED_CLUSTER, authorization_token,
    target_revision=TARGET_LEDGER, root=ROOT,
):
    """Execute original authoritative FP005 SQL with verified target checks."""
    if authorization_token != AUTHORIZATION_TOKEN:
        raise AdapterError("ADAPTER_AUTHORIZATION_REQUIRED")
    if target_revision not in ALLOWED_TARGETS:
        raise AdapterError("ADAPTER_TARGET_REVISION_INVALID")
    if config.get("productionAllowed") is not False:
        raise AdapterError("ADAPTER_PRODUCTION_FORBIDDEN")
    if expected_cluster_id == retained_cluster_id:
        raise AdapterError("ADAPTER_RETAINED_CLUSTER_FORBIDDEN")
    profile = target_from_config(profile_name, config)
    verified_sources = verify_historical_sources(root)
    versions = Path(root) / "infrastructure/database/migrations/versions"
    cluster = _verify_connection(
        connection, profile, attestation, expected_cluster_id,
    )
    _verify_base_preconditions(connection, profile)
    ledger = list(connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all())
    known = [BASE_LEDGER, *(spec["revision"] for spec in MIGRATION_INVENTORY)]
    if len(ledger) != 1 or ledger[0] not in known:
        raise AdapterError("ADAPTER_LEDGER_PREDECESSOR_MISMATCH")
    current = ledger[0]
    if current == target_revision:
        raise AdapterError("ADAPTER_TARGET_ALREADY_APPLIED")
    if known.index(current) > known.index(target_revision):
        raise AdapterError("ADAPTER_TARGET_BEFORE_CURRENT_LEDGER")
    applied = []
    for spec in MIGRATION_INVENTORY:
        if current == target_revision:
            break
        if known.index(spec["revision"]) <= known.index(current):
            continue
        if spec["down_revision"] != current:
            raise AdapterError("ADAPTER_REVISION_ORDER_INVALID")
        if spec["revision"] == TARGET_LEDGER:
            _verify_target_preconditions(connection)
        if spec["kind"] == "platform_baseline":
            for _wrapper_name, _wrapper_hash, sql_name, sql_hash in spec["executions"]:
                sql_path = versions / sql_name
                raw = sql_path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != sql_hash:
                    raise AdapterError("ADAPTER_SQL_HASH_MISMATCH")
                connection.exec_driver_sql(raw.decode("utf-8"))
        else:
            sql_path = versions / spec["sql"]
            raw = sql_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != spec["sql_sha256"]:
                raise AdapterError("ADAPTER_SQL_HASH_MISMATCH")
            connection.exec_driver_sql(raw.decode("utf-8"))
        updated = connection.execute(text(
            "UPDATE s02_migrations.alembic_version SET version_num=:next "
            "WHERE version_num=:current"
        ), {"next": spec["revision"], "current": current})
        if updated.rowcount != 1:
            raise AdapterError("ADAPTER_LEDGER_UPDATE_FAILED")
        current = spec["revision"]
        applied.append(current)
    if current != target_revision:
        raise AdapterError("ADAPTER_TARGET_NOT_REACHED")
    if target_revision == TARGET_LEDGER:
        _postconditions(connection)
    return {
        "status": "VERIFIED_TARGET_ADAPTER_APPLIED",
        "profile": profile_name,
        "clusterId": cluster,
        "database": profile.database,
        "marker": profile.marker,
        "fromLedger": ledger[0],
        "toLedger": target_revision,
        "appliedRevisions": applied,
        "verifiedSourceHashes": verified_sources,
        "productionAllowed": False,
    }
