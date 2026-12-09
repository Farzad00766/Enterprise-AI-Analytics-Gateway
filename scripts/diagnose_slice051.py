"""User-only read-only disposable target/revision check. Never exports connection data."""

import argparse
import json
import sys
from pathlib import Path

from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from slice051_diagnostics import exception_facts
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith(
        ("slice-05-1-remediation-", "slice-05-2-1-")
    ):
        parser.error("Choose a Slice05.1 remediation report in docs")
    if output.exists():
        parser.error("Evidence exists; choose a fresh output")
    engines = []
    try:
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        for key, role in (("context", "eaag_s051_context"), ("migrator", "eaag_s02_migrator")):
            engine = TestDatabase(data[key], MARKER).engine()
            engines.append(engine)
            verify_target(engine, role)
        with engines[-1].connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout='5s'"))
            revision = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
            if revision != "s051_001":
                raise RuntimeError("Unexpected revision")
        report: dict[str, object] = {
            "passed": True,
            "revision": "s051_001",
            "disposableMarkerAndRolesVerified": True,
            "scope": "Read-only metadata check; operator must separately confirm fixture safety",
        }
        code = 0
    except Exception as error:
        report = {"passed": False, "phase": "preflight", **exception_facts(error)}
        code = 1
    finally:
        for engine in engines:
            try:
                engine.dispose()
            except Exception as error:
                report = {"passed": False, "phase": "preflight-cleanup", **exception_facts(error)}
                code = 1
    output.write_text(json.dumps(report, indent=2) + "\n")
    print("Read-only preflight completed; inspect the safe report before any fixture execution")
    return code


if __name__ == "__main__":
    sys.exit(main())
