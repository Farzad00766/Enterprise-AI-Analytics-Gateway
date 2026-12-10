"""User-operated READ ONLY Slice06.1 preflight. Does not provision, migrate or clean fixtures."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def preflight() -> dict[str, Any]:
    # Read private data only on explicit user invocation; never return it or exception text.
    data = json.loads((ROOT / ".slice02-test/connections.json").read_text(encoding="utf-8"))
    engine = TestDatabase(data["migrator"], MARKER).engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            revision = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
            if revision != "s051_001":
                return {"passed": False, "reason": "unexpected-revision-stop", "revision": revision}
            roles = (
                connection.execute(
                    text(
                        "SELECT rolname,rolcanlogin,rolinherit,rolsuper,rolbypassrls,"
                        "rolcreatedb,rolcreaterole "
                        "FROM pg_roles WHERE rolname LIKE 'eaag_s06_%' ORDER BY rolname"
                    )
                )
                .mappings()
                .all()
            )
            objects = connection.execute(
                text("SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='audit')")
            ).scalar_one()
            counts = {
                "organization.organizations": connection.execute(
                    text("SELECT count(*) FROM organization.organizations")
                ).scalar_one(),
                "organization.workspaces": connection.execute(
                    text("SELECT count(*) FROM organization.workspaces")
                ).scalar_one(),
            }
            connection.rollback()
        return {
            "passed": not roles and not objects and "audit" not in data,
            "revision": revision,
            "existingAuditRoles": [dict(row) for row in roles],
            "auditSchemaPresent": bool(objects),
            "privateAuditEntryPresent": "audit" in data,
            "retainedRecordCounts": counts,
            "reason": "inspect-evidence-no-migration-authorized",
            "limitation": "Counts are not row-content preservation evidence or mutation approval",
        }
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[a-z][a-z0-9-]{0,47}", args.tag) is None:
        parser.error("Use a bounded lowercase evidence tag")
    output = ROOT / f"docs/slice-06-1-user-{args.tag}-preflight.json"
    # Reserve the file before acquiring a connection: never overwrite evidence, even on failure.
    with output.open("x", encoding="utf-8") as evidence:
        try:
            result = preflight()
        except Exception:
            result = {
                "passed": False,
                "reason": "preflight-failed-inspect-locally-no-raw-diagnostics",
            }
        result.update(
            stage="read-only-preflight", databaseMutationAuthorized=False, agentExecuted=False
        )
        evidence.write(json.dumps(result, indent=2) + "\n")
    print("Read-only preflight evidence recorded; migration remains blocked")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
