"""Read-only independent installation observations; never trust schemaInstalled."""
from sqlalchemy import text

from acc01_migrate import REQUIRED_ROLES
from isolated_validation import STATES, attest, require

SCHEMAS = ("identity", "organization", "governance", "audit", "s02_migrations", "acc01_target")
ROLES = (*REQUIRED_ROLES, "eaag_acc01_target_owner")
FAILED_RUN = "nexus-val-076335e503c74f4f8e84f4c97a42ce4d"
FAILED_CANDIDATE = "fe773a45f1981a292a0a3206bb72850d76c39c5475863be875b500f5a8aa1019"
FAILED_CLUSTER = "7721659286673702950"


def classify_installation(marker, schemas, roles, revisions, expected_marker):
    if marker is None and not schemas and not roles and not revisions:
        return "EMPTY_INSTALLATION_NOT_COMMITTED"
    require(marker == expected_marker and set(schemas) == set(SCHEMAS)
            and set(roles) == set(ROLES) and revisions in (["acc01_004"], ["acc01_005"]),
            "ambiguous-installation")
    return "INITIALIZED_" + revisions[0].upper() + "_COMMITTED"


def observe(connection, value):
    row = connection.exec_driver_sql("""
        SELECT current_database(),session_user,current_user,
         current_setting('server_version_num')::integer,
         (SELECT system_identifier::text FROM pg_control_system()),
         shobj_description(oid,'pg_database')
        FROM pg_database WHERE datname=current_database()
    """).one()
    facts = dict(database=row[0], sessionUser=row[1], currentUser=row[2], serverVersion=row[3],
                 clusterId=row[4], marker=row[5], host="127.0.0.1", port=value["port"])
    if row[5] is None:
        copy = {**value, "state": STATES[1], "clusterId": None}
        cluster = attest(copy, facts, fresh=True)
        require(value["clusterId"] == cluster, "observation-cluster")
    else:
        cluster = attest(value, facts)
    schemas = connection.exec_driver_sql(
        "SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg_%' "
        "AND nspname NOT IN ('information_schema','public') ORDER BY nspname"
    ).scalars().all()
    roles = connection.execute(text(
        "SELECT rolname FROM pg_roles WHERE rolname=ANY(:roles) ORDER BY rolname"
    ), {"roles": list(ROLES)}).scalars().all()
    ledger = connection.exec_driver_sql(
        "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL"
    ).scalar_one() if "s02_migrations" in schemas else False
    revisions = connection.exec_driver_sql(
        "SELECT version_num FROM s02_migrations.alembic_version"
    ).scalars().all() if ledger else []
    status = classify_installation(row[5], schemas, roles, revisions, value["marker"])
    if status.startswith("INITIALIZED"):
        require(connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.installation"
        ).all() == [(value["runId"], cluster)], "installation-attestation")
    return {
        "runId": value["runId"], "candidateSha256": value["candidateSha256"],
        "clusterId": cluster, "database": row[0], "marker": row[5], "schemas": schemas,
        "requiredRolesPresent": len(roles), "requiredRoleCount": len(ROLES),
        "ledgerPresent": ledger, "revisions": revisions, "installation": status,
        "readOnlyObservation": True,
    }
