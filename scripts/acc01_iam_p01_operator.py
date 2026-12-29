"""Owner-operated CLI for durable P01 IAM enrollment/admission.

No credentials are embedded and no connection occurs on import. The provisioner
connection positively verifies the isolated target and Audit capacity; the
distinct operator DB role performs only the closed enrollment/admission function.
The retained database is never selected by this script.
"""
import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import URL, text

from acc01_iam_p01_upgrade import verify_target
from acc01_migrate import _engine, read_secret, require_attestation
from eaag_control_plane.iam_operator import IamP01OperatorProvisioner
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.values import PrincipalReference, PrincipalType, OrganizationId
from eaag_identity_adapters.security import OpaqueTokens, Clock
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import DEMO_DATABASE, DEMO_PORT, IAM_P01_REVISION
from eaag_persistence.iam_capacity import admit_iam_workload

CONFIRM = "OPERATE-ACC01-IAM-P01-TASK-OWNED-DEMO"


def _subject(value):
    if not isinstance(value, str) or not value:
        raise AuthorizationDenied("Explicit human principal required")
    return PrincipalReference(value, PrincipalType.HUMAN_USER)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--operation", required=True,
                        choices=["enroll-platform", "admit-organization"])
    parser.add_argument("--operator", required=True)
    parser.add_argument("--actor")
    parser.add_argument("--subject", required=True)
    parser.add_argument("--assignment-id")
    parser.add_argument("--organization-id")
    parser.add_argument("--approved-audit-body-sha256", required=True)
    parser.add_argument("--approved-max-database-bytes", required=True, type=int)
    args = parser.parse_args()
    engine = operator_engine = None
    try:
        attestation = require_attestation(json.loads(Path(args.attestation).read_text("utf-8")))
        output = Path(args.output)
        if output.exists() or output.is_symlink() or not output.parent.is_dir():
            raise AuthorizationDenied("Fresh external evidence path required")
        secret_dir = Path(args.secrets)
        if not secret_dir.is_dir() or secret_dir.is_symlink():
            raise AuthorizationDenied("Owner secret directory required")
        provisioner_secret = secret_dir / "provisioner_password"
        operator_secret = secret_dir / "operator_password"
        if not provisioner_secret.is_file() or provisioner_secret.is_symlink() or \
                not operator_secret.is_file() or operator_secret.is_symlink():
            raise AuthorizationDenied("Owner role secrets unavailable")
        engine = _engine(URL.create(
            "postgresql+psycopg", username="acc01_provisioner",
            password=read_secret(provisioner_secret), host="127.0.0.1",
            port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        operator_engine = _engine(URL.create(
            "postgresql+psycopg", username="eaag_fp005_operator",
            password=read_secret(operator_secret), host="127.0.0.1",
            port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        with engine.connect() as connection:
            verify_target(connection, attestation, IAM_P01_REVISION)
            admit_iam_workload(
                lambda statement, params: connection.execute(text(statement), params),
                target_verified=True, planned_events=4,
                approved_function_body_sha256=args.approved_audit_body_sha256,
                approved_max_database_bytes=args.approved_max_database_bytes,
            )
        provisioner = IamP01OperatorProvisioner(
            operator_engine.connect, _subject(args.operator), OpaqueTokens(), Clock(),
        )
        if args.operation == "enroll-platform":
            if args.assignment_id is None or args.actor is not None or args.organization_id is not None:
                raise AuthorizationDenied("Exact enrollment arguments required")
            result = provisioner.enroll_platform(_subject(args.subject), args.assignment_id)
        else:
            if args.actor is None or args.organization_id is None or args.assignment_id is not None:
                raise AuthorizationDenied("Exact admission arguments required")
            result = provisioner.admit_organization_subject(
                _subject(args.actor), OrganizationId(args.organization_id), _subject(args.subject),
            )
        with output.open("x", encoding="utf-8") as stream:
            json.dump({
                "schemaVersion": "acc01-iam-p01-operator-v1", "status": "passed",
                "operation": args.operation, "result": result,
                "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
                "revision": IAM_P01_REVISION, "productionAllowed": False,
            }, stream, indent=2)
            stream.write("\n")
    except Exception as error:
        print(
            "ACC-01-IAM-P01 operator diagnostic; sqlstate=" + (safe_sqlstate(error) or "none"),
            file=sys.stderr,
        )
        raise SystemExit("ACC-01-IAM-P01 operator operation failed closed") from None
    finally:
        for value in (engine, operator_engine):
            if value is not None:
                try:
                    value.dispose()
                except Exception:
                    pass


if __name__ == "__main__":
    main()
