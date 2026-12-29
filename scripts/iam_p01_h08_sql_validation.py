"""Owner-only READ-ONLY H08 policy/ACL regressions on the new 007 target."""
from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from acc01_migrate import _engine, read_secret
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from iam_p01_permission_successor import PRESERVED_RUNS, verify_permission_successor
from iam_p01_h08_permission_inspect import policy_form
from isolated_validation import require

ACTIVITY = "audit.iam_p01_activity(text,text,text)"
APPEND = ("audit.iam_p01_append_platform(text,text,timestamptz,text,text,text,text,text,"
          "text,text,text,text,text,text,text,text)")
BASE_ROW = {
    "scope_type": "platform", "organization_id": None, "workspace_id": None,
    "schema_version": "v1alpha1", "reason_code": "iam-p01",
    "actor_resolution": "authenticated", "principal_type": "human-user",
    "principal_id": "h08-actor", "classification": "internal", "changed_field_names": "[]",
    "execution_id": None, "policy_decision_id": None, "attempt_id": None, "destination_id": None,
    "resource_revision": None, "event_type": "principal-change", "action": "identity.create",
    "outcome": "succeeded", "resource_kind": "principal", "resource_id": "h08-subject",
}


def policy_cases(role):
    cases = []
    for action in ("identity.create", "identity.update", "identity.suspend",
                   "identity.reactivate", "identity.sessions.revoke"):
        cases.append(({"action": action}, role == "eaag_fp005_management"))
    cases.append(({"action": "identity.management.enroll", "event_type": "role-assignment"},
                  role == "eaag_fp005_operator"))
    cases.append(({
        "action": "membership.add", "event_type": "authorization-denied", "outcome": "denied",
        "resource_kind": None, "resource_id": None,
    }, role == "eaag_fp005_management"))
    for changes in (
        {"event_type": "membership-change"}, {"event_type": "arbitrary-event"},
        {"event_type": "principal-change", "action": "identity.subject.admit"},
        {"scope_type": "organization", "organization_id": "h08-foreign-org"},
        {"scope_type": "workspace", "organization_id": "h08-foreign-org", "workspace_id": "h08-foreign-ws"},
        {"organization_id": "h08-foreign-org"}, {"workspace_id": "h08-foreign-ws"},
        {"schema_version": "v1alpha2"}, {"reason_code": "other"},
        {"actor_resolution": "unresolved"}, {"principal_type": "service-account"},
        {"classification": "restricted"}, {"changed_field_names": '["password"]'},
        {"resource_revision": "v1"}, {"resource_id": None}, {"outcome": "failed"},
        {"execution_id": "h08-execution"},
    ):
        cases.append((changes, False))
    return [({**BASE_ROW, **changes}, expected) for changes, expected in cases]


def validate_h08(run):
    require(run.value["runId"] not in PRESERVED_RUNS, "historical-target-preserved")
    engine = run.owner_engine()
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            verify_permission_successor(connection)
            rows = connection.exec_driver_sql(
                "SELECT polname,pg_get_expr(polwithcheck,polrelid) AS expression "
                "FROM pg_policy WHERE polrelid='audit.events'::regclass "
                "AND polname IN ('fp004_platform_writer_insert','iam_p01_platform_writer_insert_v2')"
            ).mappings().all()
            expressions = {row["polname"]: row["expression"] for row in rows}
            require(len(expressions) == 2, "h08-policy-inventory")
            require(policy_form(expressions["fp004_platform_writer_insert"]) ==
                    "PINNED_IDENTITY_ONLY_PLATFORM", "h08-historical-policy-form")
            require(policy_form(expressions["iam_p01_platform_writer_insert_v2"]) ==
                    "PINNED_IAM_PLATFORM_INSERT_V2", "h08-successor-policy-form")
    finally:
        engine.dispose()
    # Catalog text is executable here ONLY after exact pinned-source AST equality,
    # on an already verified new test target; no arbitrary policy evaluation.
    combined = "(" + expressions["fp004_platform_writer_insert"] + ") OR (" + expressions[
        "iam_p01_platform_writer_insert_v2"] + ")"
    projection = ",".join(
        "CAST(:" + key + " AS " + ("jsonb" if key == "changed_field_names" else "varchar") +
        ") AS " + key for key in BASE_ROW
    )
    statement = text("SELECT coalesce((" + combined + "),false) FROM (SELECT " + projection + ") candidate")
    checked = 0
    for role in ("eaag_fp005_operator", "eaag_fp005_management", "eaag_s03_identity"):
        engine = _engine(URL.create(
            "postgresql+psycopg", username=role, password=read_secret(run.credentials / role),
            host="127.0.0.1", port=run.value["port"], database=run.value["database"],
        ))
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                for row, expected in policy_cases(role):
                    require(connection.execute(statement, row).scalar_one() is expected,
                            "h08-policy-row-regression")
                    checked += 1
                # Historical authentication/resource-read behavior is preserved.
                for event_type in ("authentication", "resource-read"):
                    require(connection.execute(statement, {
                        **BASE_ROW, "event_type": event_type,
                    }).scalar_one() is True, "h08-historical-event-compatibility")
                    checked += 1
                for signature in (ACTIVITY, APPEND):
                    require(connection.execute(text(
                        "SELECT has_function_privilege(current_user,:signature,'EXECUTE')"
                    ), {"signature": signature}).scalar_one() is False, "h08-private-function-exposed")
            with engine.connect() as connection:
                try:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    try:
                        connection.exec_driver_sql("SELECT audit.iam_p01_activity(NULL,NULL,'h08-foreign')")
                    except DBAPIError as error:
                        require(safe_sqlstate(error) == "42501", "h08-direct-activity-denial")
                    else:
                        require(False, "h08-direct-activity-permitted")
                finally:
                    connection.rollback()
        finally:
            engine.dispose()
    return {"policyRowsChecked": checked, "privateActivityAndAppendDenied": True,
            "historicalPoliciesUnchanged": True, "readOnly": True}
