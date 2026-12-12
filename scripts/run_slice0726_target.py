"""Separate owner-only initialization, migration and verification of the Policy target."""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from audit_lease_evidence import publish_json
from audit_validation import LOGINS, OWNERS
from run_slice0723_offline import ROOT, verify_inputs
from run_slice0723_recovery import canonical_sha
from slice0726_target import DATABASE, MARKER, PORT, ROLES, VERSION, load_target, read_policy
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

COMPOSE = ROOT / "infrastructure/database/testing/compose.s0726-policy.yaml"
ADMIN = "eaag_s02_admin"
GRANTS = {
    "eaag_s041_identity_cap": "identity",
    "eaag_s041_governance_cap": "governance,organization",
    "eaag_s051_identity_read": "identity",
    "eaag_s051_organization_read": "organization",
    "eaag_s051_governance_read": "governance",
}


def docker(*args):
    p = subprocess.run(["docker", *args], capture_output=True, check=False, text=True)
    if p.returncode:
        raise ValueError("isolated-policy-container-verification-failed")
    return p.stdout.strip()


def container_identity(info):
    labels = info["Config"]["Labels"]
    port = info["NetworkSettings"]["Ports"].get("5432/tcp")
    mounts = [m for m in info["Mounts"] if m["Destination"] == "/var/lib/postgresql/data"]
    if (
        info["Config"]["Image"] != "postgres:17.7-bookworm"
        or labels.get("com.docker.compose.project") != "eaag-s0726-policy"
        or labels.get("eaag.test-only") != "s0726-policy-isolated"
        or port != [{"HostIp": "127.0.0.1", "HostPort": str(PORT)}]
        or len(mounts) != 1
        or mounts[0].get("Type") != "volume"
        or mounts[0].get("Name") != "eaag-s0726-policy-data"
    ):
        raise ValueError("unapproved-policy-container")


def private_path(value):
    path = Path(value).resolve()
    if ".slice02-test" in (part.casefold() for part in path.parts) or path.is_relative_to(ROOT):
        raise ValueError("policy-credentials-must-be-outside-review-workspace")
    return path


def admin_engine(password_file):
    container = docker("compose", "-f", str(COMPOSE), "ps", "-q", "postgres")
    if not re.fullmatch(r"[a-f0-9]{12,64}", container):
        raise ValueError("unexpected-policy-container-identifier")
    container_identity(json.loads(docker("inspect", container))[0])
    cluster = docker(
        "exec",
        container,
        "psql",
        "-At",
        "-U",
        ADMIN,
        "-d",
        DATABASE,
        "-c",
        "SELECT system_identifier FROM pg_control_system()",
    )
    if not re.fullmatch(r"[0-9]{10,24}", cluster):
        raise ValueError("unapproved-policy-cluster-identifier")
    password = private_path(password_file).read_text(encoding="utf-8").strip()
    if len(password) < 32:
        raise ValueError("invalid-dedicated-admin-secret")
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username=ADMIN,
            password=password,
            host="127.0.0.1",
            port=PORT,
            database=DATABASE,
        ),
        hide_parameters=True,
        echo=False,
        connect_args={"connect_timeout": 5},
    )
    return engine, cluster


def check_admin(c, cluster):
    expected = (DATABASE, ADMIN, ADMIN, VERSION, cluster)
    row = c.execute(
        text(
            "SELECT current_database(),session_user,current_user,"
            "current_setting('server_version_num')::integer,"
            "(SELECT system_identifier::text FROM pg_control_system())"
        )
    ).one()
    if tuple(row) != expected:
        raise ValueError("isolated-policy-admin-target-mismatch")


def initialize(admin, cluster, output):
    target_id = secrets.token_hex(16)
    keys = ROLES | LOGINS
    passwords = {key: secrets.token_hex(24) for key in keys}
    if output.exists():
        raise FileExistsError("policy-configuration-already-exists")
    with admin.begin() as c:
        check_admin(c, cluster)
        if c.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname LIKE 'eaag_%' "
                "AND rolname<>current_user) OR EXISTS(SELECT 1 FROM pg_namespace "
                "WHERE nspname NOT LIKE 'pg_%' AND nspname NOT IN ('information_schema','public'))"
            )
        ).scalar_one():
            raise ValueError("policy-target-is-not-fresh")
        # Identifiers are fixed reviewed constants or locally generated hex.
        c.exec_driver_sql(f"CREATE ROLE s0726_target_{target_id} NOLOGIN")
        c.exec_driver_sql("CREATE ROLE eaag_s02_owner NOLOGIN")
        for role in (*GRANTS, *OWNERS):
            c.exec_driver_sql(f"CREATE ROLE {role} NOLOGIN NOINHERIT")
        for key, role in keys.items():
            inherit = "INHERIT" if key == "migrator" else "NOINHERIT"
            c.exec_driver_sql(f"CREATE ROLE {role} LOGIN {inherit} PASSWORD '{passwords[key]}'")
            c.exec_driver_sql(f"GRANT CONNECT ON DATABASE {DATABASE} TO {role}")
        owners = ",".join(("eaag_s02_owner", *GRANTS))
        c.exec_driver_sql(f"GRANT {owners} TO eaag_s02_migrator")
        for sql in (
            f"REVOKE ALL ON DATABASE {DATABASE} FROM PUBLIC",
            f"GRANT CREATE ON DATABASE {DATABASE} TO eaag_s02_owner,eaag_s02_migrator",
            f"GRANT TEMPORARY ON DATABASE {DATABASE} TO eaag_s02_migrator",
            "REVOKE ALL ON SCHEMA public FROM PUBLIC",
            "CREATE SCHEMA s02_migrations AUTHORIZATION eaag_s02_migrator",
            f"COMMENT ON DATABASE {DATABASE} IS '{MARKER}'",
        ):
            c.exec_driver_sql(sql)
    urls = {
        key: URL.create(
            "postgresql+psycopg",
            username=role,
            password=passwords[key],
            host="127.0.0.1",
            port=PORT,
            database=DATABASE,
        ).render_as_string(hide_password=False)
        for key, role in ROLES.items()
    }
    fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump({"targetId": target_id, "connections": urls}, file)
        file.write("\n")


def upgrade(c, revision):
    config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
    config.attributes.update(
        connection=c,
        audit_candidate_validation="slice062-v1",
        audit_lease_validation="slice063-v1",
        audit_integrity_validation="slice064-v1",
        audit_attribution_validation="slice072-v1",
    )
    command.upgrade(config, revision)


def support(c, name):
    c.exec_driver_sql((COMPOSE.parent / f"s0726_support_{name}.sql").read_text(encoding="utf-8"))


def migrations(c):
    if c.execute(
        text("SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL")
    ).scalar_one():
        raise ValueError("policy-migration-requires-fresh-ledger")
    upgrade(c, "s03_001")
    support(c, "03")
    upgrade(c, "s04_003")
    support(c, "04")
    for role, schema in GRANTS.items():
        if role.startswith("eaag_s041"):
            c.exec_driver_sql(f"GRANT CREATE ON SCHEMA {schema} TO {role}")
    upgrade(c, "s041_003")
    for role, schema in GRANTS.items():
        if role.startswith("eaag_s041"):
            c.exec_driver_sql(f"REVOKE CREATE ON SCHEMA {schema} FROM {role}")
    support(c, "041")
    for role, schema in GRANTS.items():
        if role.startswith("eaag_s051"):
            c.exec_driver_sql(f"GRANT CREATE ON SCHEMA {schema} TO {role}")
    upgrade(c, "s051_001")
    for role, schema in GRANTS.items():
        if role.startswith("eaag_s051"):
            c.exec_driver_sql(f"REVOKE CREATE ON SCHEMA {schema} FROM {role}")
    upgrade(c, "s06_001")
    support(c, "06")


@contextmanager
def temporary_memberships(admin, cluster, target, roles, *, inherit):
    with admin.begin() as c:
        check_admin(c, cluster)
        if not c.execute(
            text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:marker)"),
            {"marker": "s0726_target_" + target.target_id},
        ).scalar_one():
            raise ValueError("migration-target-config-substitution")
        if c.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_auth_members m "
                "JOIN pg_roles r ON r.oid=m.roleid JOIN pg_roles u ON u.oid=m.member "
                "WHERE r.rolname=ANY(:roles) AND u.rolname='eaag_s02_migrator')"
            ),
            {"roles": list(OWNERS)},
        ).scalar_one():
            raise ValueError("unexpected-existing-audit-migration-membership")
        for role in roles:
            option = "" if inherit else " WITH INHERIT FALSE"
            c.exec_driver_sql(f"GRANT {role} TO eaag_s02_migrator{option}")
    try:
        yield
    finally:
        with admin.begin() as c:
            check_admin(c, cluster)
            for role in roles:
                c.exec_driver_sql(f"REVOKE {role} FROM eaag_s02_migrator")


def migrate(admin, cluster, target):
    engine = target.engine("migrator")
    try:
        with temporary_memberships(admin, cluster, target, OWNERS, inherit=True):
            with engine.begin() as c:
                migrations(c)
        for revision, roles in (
            ("s063_001", ("eaag_s06_audit_delivery",)),
            ("s064_001", ("eaag_s06_audit_delivery",)),
            ("s072_001", OWNERS),
        ):
            with temporary_memberships(admin, cluster, target, roles, inherit=False):
                with engine.begin() as c:
                    upgrade(c, revision)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("initialize", "migrate", "verify"), required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--admin-file")
    parser.add_argument("--output")
    parser.add_argument("--authorize-owner", action="store_true", required=True)
    parser.add_argument("--reviewed-source-sha", required=True)
    args = parser.parse_args()
    config = private_path(args.config)
    if args.reviewed_source_sha != canonical_sha(verify_inputs()[1]):
        parser.error("independently-reviewed-source-digest-required")
    if args.stage == "verify":
        if args.admin_file is not None or not args.output:
            parser.error("verification needs only config and a fresh evidence path")
        target = load_target(config)
        publish_json(
            Path(args.output), {"identity": target.identity, "capture": read_policy(target)}
        )
        return
    if not args.admin_file or args.output is not None:
        parser.error("initialize or migrate needs the dedicated admin file")
    admin, cluster = admin_engine(args.admin_file)
    try:
        if args.stage == "initialize":
            initialize(admin, cluster, config)
        else:
            migrate(admin, cluster, load_target(config))
    finally:
        admin.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Provisioning failures can carry credentials or driver SQL in their details.
        print(
            f"Policy target operation failed ({type(error).__name__}). Stop for owner review.",
            file=sys.stderr,
        )
        sys.exit(1)
