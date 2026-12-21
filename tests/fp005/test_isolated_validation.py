"""Pure ownership/state regression tests; never connects to Docker or PostgreSQL."""
import copy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("isolated_validation", ROOT / "scripts/isolated_validation.py")
validation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validation)


def plan():
    return validation.plan("a" * 64, "postgres@sha256:" + "b" * 64)


def resources(value):
    return {
        kind: {"name": row["name"], "id": kind + "-unique",
               "labels": validation.labels(value)}
        for kind, row in value["resources"].items()
    }


def bind(value):
    observed = resources(value)
    for kind, row in observed.items():
        value["resources"][kind]["id"] = validation.verify_resource(
            value, kind, row, allow_bind=True)
    value["clusterId"] = "7999999999999999999"
    value["port"] = 60001
    value["imageId"] = "sha256:" + "d" * 64
    return observed


def sealed():
    value = plan()
    bind(value)
    for state in validation.STATES[1:8]:
        validation.advance(value, state, {"passed": True})
    value["suite"] = "r02"
    value["result"] = {
        "passed": True, "principalCases": 24, "timezoneOffsetInstants": 2, "denialCases": 8,
        **dict.fromkeys(("runtimeIdentity", "securityEnvelope", "preservation",
                         "migrationInventory", "fixtureLifecycle", "timezoneParity"), True),
    }
    return value


def test_unique_environment_identity():
    assert plan()["runId"] != plan()["runId"]


@pytest.mark.parametrize("key,value", [
    ("runId", "acc01-7eab8fbbf0784d6ab757eddeca657a9d"),
    ("database", "eaag_acc01_demo"), ("project", "acc01-retained"),
    ("marker", "eaag-acc01-task-owned-demo-v1"),
])
def test_retained_identity_rejected(key, value):
    record = plan()
    record[key] = value
    with pytest.raises(validation.ValidationRejected):
        validation.validate_plan(record)


def test_resource_collision_rejected():
    value = plan()
    observed = resources(value)["container"]
    observed["labels"]["nexus.validation.run"] = plan()["runId"]
    with pytest.raises(validation.ValidationRejected):
        validation.verify_resource(value, "container", observed, allow_bind=True)


def test_cluster_mismatch_rejected():
    value = plan()
    value["port"] = 60001
    observed = dict(database=value["database"], sessionUser="nexus_validation_owner",
                    currentUser="nexus_validation_owner", host="127.0.0.1",
                    port=60001, clusterId=validation.RETAINED_CLUSTER, serverVersion=170007,
                    marker=value["marker"])
    with pytest.raises(validation.ValidationRejected):
        validation.attest(value, observed)


def test_resources_must_be_bound_before_cleanup():
    value = plan()
    with pytest.raises(validation.ValidationRejected):
        validation.cleanup_preflight(value, resources(value), evidence_preserved=True)


def test_fixture_transition_cannot_skip_predecessor():
    value = plan()
    with pytest.raises(validation.ValidationRejected):
        validation.advance(value, validation.STATES[4], {"passed": True})


def runtime():
    return {"sessionUser": "eaag_s03_identity", "currentUser": "eaag_s03_identity",
            **dict.fromkeys(("superuser", "bypassRls", "inherit", "createRole", "createDb",
                             "replication", "memberships", "tenantTableAccess",
                             "fixturePrivileges"), False)}


def test_runtime_identity_is_independent():
    observed = runtime()
    observed["sessionUser"] = "eaag_s041_coordination"
    with pytest.raises(validation.ValidationRejected):
        validation.verify_runtime(observed)


@pytest.mark.parametrize("flag", [
    "superuser", "bypassRls", "inherit", "createRole", "createDb", "replication",
    "memberships", "tenantTableAccess", "fixturePrivileges",
])
def test_unexpected_runtime_privileges_rejected(flag):
    observed = runtime()
    observed[flag] = True
    with pytest.raises(validation.ValidationRejected):
        validation.verify_runtime(observed)


def test_valid_runtime_profile():
    validation.verify_runtime(runtime())


def test_predecessor_order():
    value = plan()
    for state in validation.STATES[1:4]:
        validation.advance(value, state, {"passed": True})
    assert value["state"] == "VALIDATION_PREDECESSOR_READY"


def test_failure_cannot_advance():
    value = plan()
    value["state"] = "VALIDATION_FAILED"
    with pytest.raises(validation.ValidationRejected):
        validation.advance(value, validation.STATES[1], {"passed": True})


def test_replay_rejected():
    value = plan()
    validation.advance(value, validation.STATES[1], {"passed": True})
    with pytest.raises(validation.ValidationRejected):
        validation.advance(value, validation.STATES[1], {"passed": True})


def test_candidate_mismatch():
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(sealed(), "c" * 64)


def test_missing_behavioral_evidence():
    value = sealed()
    del value["result"]["runtimeIdentity"]
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(value, value["candidateSha256"])


def test_interrupted_state_is_not_sealed():
    value = sealed()
    value["state"] = "VALIDATION_FIXTURES_PROVISIONED"
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(value, value["candidateSha256"])


def test_partial_ownership_rejected():
    value = plan()
    observations = bind(value)
    del observations["network"]
    with pytest.raises(validation.ValidationRejected):
        validation.cleanup_preflight(value, observations, evidence_preserved=True)


def test_cleanup_exact_ownership():
    value = plan()
    observations = bind(value)
    assert validation.cleanup_preflight(value, observations, evidence_preserved=True) == (
        "container-unique", "volume-unique", "network-unique")


def test_cleanup_preserves_evidence_first():
    value = plan()
    observations = bind(value)
    with pytest.raises(validation.ValidationRejected):
        validation.cleanup_preflight(value, observations, evidence_preserved=False)


def test_retained_resource_deletion_rejected():
    value = plan()
    observations = bind(value)
    observations["volume"]["name"] = "acc01_postgres_data"
    with pytest.raises(validation.ValidationRejected):
        validation.cleanup_preflight(value, observations, evidence_preserved=True)


def test_public_diagnostics_are_category_only():
    with pytest.raises(validation.ValidationRejected) as error:
        validation.require(False, "runtime-envelope")
    assert str(error.value) == "runtime-envelope"


def test_partial_result_never_accepts():
    value = sealed()
    value["result"]["principalCases"] = 23
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(value, value["candidateSha256"])


def test_frozen_sources():
    for name, digest in validation.FROZEN.items():
        assert validation.sha256(ROOT / "deployments/local/acc01/migrations" / name) == digest


def test_retained_migration_requires_complete_evidence():
    value = sealed()
    validation.require_sealed(value, value["candidateSha256"])
    partial = copy.deepcopy(value)
    partial["events"].pop(3)
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(partial, partial["candidateSha256"])


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import isolated_r02_validation
    return isolated_r02_validation


def test_unauthorized_fixture_writer_is_rejected(runner, monkeypatch):
    from unittest.mock import MagicMock
    run = object.__new__(runner.Run)
    run.value = plan()
    monkeypatch.setattr(runner, "verify_all", lambda value: None)
    connection = MagicMock()
    connection.exec_driver_sql.return_value.one.return_value = (
        "acc01_provisioner", "acc01_provisioner", True, False, False, False, "serializable")
    with pytest.raises(runner.require.__globals__["ValidationRejected"]):
        run.writer(connection)


def test_valid_fixture_lifecycle_uses_coordinated_disable(runner, monkeypatch):
    from unittest.mock import MagicMock
    import isolated_r02_suite
    connection = MagicMock()
    result = isolated_r02_suite.fixture(connection, plan()["runId"])
    statements = [str(call.args[0]) for call in connection.execute.call_args_list]
    principal_inserts = [s for s in statements if "INSERT INTO identity.principals" in s]
    assert len(principal_inserts) == 7
    assert all("'active',1" in s for s in principal_inserts)
    member_index = next(i for i, s in enumerate(statements)
                        if "INSERT INTO organization.organization_memberships" in s)
    disable_index = next(i for i, s in enumerate(statements) if "identity.disable_coordinated" in s)
    assert member_index < disable_index
    assert result["org"] != result["other"]


def test_additive_failure_never_seals():
    value = plan()
    for state in validation.STATES[1:5]:
        validation.advance(value, state, {"passed": True})
    # A failed migration result cannot advance to migration verified.
    with pytest.raises(validation.ValidationRejected):
        validation.advance(value, validation.STATES[5], {"passed": False})
    with pytest.raises(validation.ValidationRejected):
        validation.require_sealed(value, value["candidateSha256"])


def test_fresh_attestation_cannot_adopt_marked_database():
    value = plan()
    value["state"] = validation.STATES[1]
    value["port"] = 60001
    observed = dict(database=value["database"], sessionUser="nexus_validation_owner",
                    currentUser="nexus_validation_owner", host="127.0.0.1",
                    port=60001, clusterId="7999999999999999999", serverVersion=170007,
                    marker=value["marker"])
    with pytest.raises(validation.ValidationRejected):
        validation.attest(value, observed, fresh=True)


def test_docker_failure_does_not_expose_external_output(runner, monkeypatch):
    from types import SimpleNamespace
    import isolated_validation_docker as adapter
    monkeypatch.setattr(adapter.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=1, stdout="password=private-value", stderr="postgresql://private-uri"))
    with pytest.raises(Exception) as error:
        adapter.docker("container", "inspect", "known-id")
    assert str(error.value) == "docker-operation"


def test_cleanup_journals_before_delete_and_resumes_interruption(runner, monkeypatch, tmp_path):
    import json
    import isolated_validation_docker as adapter
    value = plan()
    observed = bind(value)
    for row in observed.values():
        row["raw"] = {"Containers": {}}
    monkeypatch.setattr(adapter, "verify_all", lambda v: observed)
    monkeypatch.setattr(adapter, "inspect", lambda kind, identifier: observed[kind])
    remaining = set(observed)
    fail_volume = [True]
    removed = []

    def docker(*arguments, **kwargs):
        if arguments[1] == "ls":
            if "--filter" in arguments:
                return ""  # Volume is not attached after container removal.
            kind = arguments[0]
            if kind not in remaining:
                return ""
            row = observed[kind]
            return json.dumps({"ID": row["id"], "Name": row["name"], "Names": row["name"]})
        if arguments[1] == "stop":
            return ""
        assert arguments[1] == "rm"
        assert (tmp_path / "cleanup-preflight.json").is_file()
        journal = json.loads((tmp_path / "cleanup-journal.json").read_text("utf-8"))
        assert journal["intent"] == arguments[0]
        if arguments[0] == "volume" and fail_volume[0]:
            fail_volume[0] = False
            raise RuntimeError("simulated interruption")
        removed.append(arguments[0])
        remaining.remove(arguments[0])
        return ""

    monkeypatch.setattr(adapter, "docker", docker)
    with pytest.raises(RuntimeError):
        adapter.cleanup(value, tmp_path / "ownership.json", lambda: None)
    assert removed == ["container"]
    # Recovery uses the preserved independent attestation proof, not another
    # SQL connection to a container which has already been removed.
    adapter.cleanup(value, tmp_path / "ownership.json",
                    lambda: pytest.fail("must not reattest removed container"))
    assert removed == ["container", "volume", "network"]
    journal = json.loads((tmp_path / "cleanup-journal.json").read_text("utf-8"))
    assert journal["completed"] == removed


def test_retained_entrypoint_contains_no_fixture_execution():
    source = (ROOT / "scripts/acc01_r02_structural_migration.py").read_text("utf-8")
    assert "require_sealed(evidence, candidate)" in source
    assert source.index("require_sealed(evidence, candidate)") < source.index("engine = _engine(")
    assert "verify_parity(" not in source and "fixture(connection" not in source
    assert "independent-committed-verification" in source


def topology(value, *, internal=False, bindings=None):
    observed = bind(value)
    container_id = observed["container"]["id"]
    network_id = observed["network"]["id"]
    network_name = value["resources"]["network"]["name"]
    observed["container"]["raw"] = {
        "Id": container_id, "Image": value["imageId"],
        "Config": {"Image": value["image"]},
        "State": {"Running": True, "Health": {"Status": "healthy"}},
        "HostConfig": {"NetworkMode": network_name},
        "NetworkSettings": {
            "Ports": {"5432/tcp": bindings if bindings is not None else [
                {"HostIp": "127.0.0.1", "HostPort": "60001"}]},
            "Networks": {network_name: {"NetworkID": network_id}},
        },
        "Mounts": [
            {"Destination": "/var/lib/postgresql/data", "Type": "volume",
             "Name": value["resources"]["volume"]["name"]},
            {"Destination": "/run/secrets/bootstrap", "Type": "bind"},
        ],
    }
    observed["network"]["raw"] = {
        "Driver": "bridge", "Internal": internal, "Containers": {container_id: {}},
    }
    return observed


def test_correct_bridge_and_dynamic_loopback(runner, monkeypatch):
    import isolated_validation_docker as adapter
    value = plan()
    observed = topology(value)
    adapter.verify_topology(value, observed)
    assert adapter.published_port(observed["container"]["raw"]) == 60001
    monkeypatch.setattr(adapter, "inspect", lambda kind, name: observed[kind])
    assert adapter.verify_all(value) == observed


@pytest.mark.parametrize("ports", [{}, {"5432/tcp": []}, {"5432/tcp": None}])
def test_missing_effective_publication_has_specific_reason(runner, ports):
    import isolated_validation_docker as adapter
    with pytest.raises(adapter.ValidationRejected) as error:
        adapter.published_port({"NetworkSettings": {"Ports": ports}})
    assert adapter.failure_reason(error.value, "environment-create") == "PORT_PUBLICATION_MISSING"


@pytest.mark.parametrize("host,port", [
    ("0.0.0.0", "60001"), ("::", "60001"), ("192.168.1.1", "60001"),
    ("127.0.0.1", "0"), ("127.0.0.1", "55489"), ("127.0.0.1", "55485"),
    ("127.0.0.1", "8765"), ("127.0.0.1", "65536"), ("127.0.0.1", "not-a-port"),
])
def test_invalid_or_retained_port_rejected(runner, host, port):
    import isolated_validation_docker as adapter
    with pytest.raises(adapter.ValidationRejected) as error:
        adapter.published_port({"NetworkSettings": {"Ports": {
            "5432/tcp": [{"HostIp": host, "HostPort": port}],
        }}})
    assert adapter.failure_reason(error.value, "environment-create") == "INVALID_LOOPBACK_BINDING"


def test_multiple_postgresql_bindings_and_extra_published_ports_rejected(runner):
    import isolated_validation_docker as adapter
    binding = {"HostIp": "127.0.0.1", "HostPort": "60001"}
    for ports in (
        {"5432/tcp": [binding, {**binding, "HostPort": "60002"}]},
        {"5432/tcp": [binding], "9999/tcp": [binding]},
    ):
        with pytest.raises(adapter.ValidationRejected):
            adapter.published_port({"NetworkSettings": {"Ports": ports}})


@pytest.mark.parametrize("mutation", ["attachment", "host", "internal", "driver", "extra-endpoint"])
def test_unexpected_topology_rejected(runner, mutation):
    import isolated_validation_docker as adapter
    value = plan()
    observed = topology(value)
    raw = observed["container"]["raw"]
    if mutation == "attachment":
        raw["NetworkSettings"]["Networks"]["unexpected"] = {"NetworkID": "foreign"}
    elif mutation == "host":
        raw["HostConfig"]["NetworkMode"] = "host"
    elif mutation == "internal":
        observed["network"]["raw"]["Internal"] = True
    elif mutation == "driver":
        observed["network"]["raw"]["Driver"] = "overlay"
    else:
        observed["network"]["raw"]["Containers"]["foreign-container"] = {}
    with pytest.raises(adapter.ValidationRejected) as error:
        adapter.verify_topology(value, observed)
    assert adapter.failure_reason(error.value, "environment-create") == "UNEXPECTED_NETWORK_TOPOLOGY"


def legacy_value(module):
    value = plan()
    run = module.LEGACY_RUN
    value.update(
        runId=run, project=run, database="nexus_val_" + run.removeprefix("nexus-val-"),
        marker="nexus-validation:" + run, candidateSha256=module.LEGACY_CANDIDATE,
        state="VALIDATION_CLEANUP_PENDING",
    )
    for kind, suffix in (("container", "-postgres-1"), ("volume", "_postgres_data"),
                         ("network", "_isolated")):
        value["resources"][kind] = {"name": run + suffix, "id": kind + "-unique"}
    return value


def local_row(value):
    return {
        "database": value["database"], "sessionUser": "nexus_validation_owner",
        "currentUser": "nexus_validation_owner", "serverVersion": 170007,
        "serverPort": 5432, "clientAddress": "127.0.0.1", "readOnly": "on",
        "scramHostOnly": True, "empty": True, "marker": None,
        "clusterId": "7999999999999999999",
    }


def test_legacy_recovery_uses_authenticated_readonly_container_tcp(runner, monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace
    import isolated_validation_legacy as legacy
    value = legacy_value(legacy)
    observed = topology(value, internal=True, bindings=[])
    value.update(port=None, clusterId=None)
    monkeypatch.setattr(legacy, "inspect", lambda kind, identifier: observed[kind])
    monkeypatch.setattr(legacy, "docker", lambda *args: json.dumps([{"RepoDigests": [value["image"]]}]))

    def execute(arguments, **kwargs):
        assert arguments[:3] == ["docker", "exec", "-i"]
        assert value["resources"]["container"]["id"] in arguments
        assert 'export PGPASSWORD="$(cat /run/secrets/bootstrap)"' in arguments[6]
        assert "-h 127.0.0.1 -p 5432" in arguments[6]
        assert kwargs["input"].strip().startswith("BEGIN READ ONLY;")
        return SimpleNamespace(returncode=0, stdout=json.dumps(local_row(value)), stderr="")

    monkeypatch.setattr(legacy.subprocess, "run", execute)
    legacy.attest_legacy(value, tmp_path)
    assert value["port"] is None
    assert value["clusterId"] == "7999999999999999999"
    proof = json.loads((tmp_path / "legacy-attestation.json").read_text("utf-8"))
    assert proof["candidateSha256"] == legacy.LEGACY_CANDIDATE
    assert proof["validationPassed"] is False
    assert "password" not in json.dumps(proof).lower()


@pytest.mark.parametrize("change", ["candidate", "unbound", "cluster", "identity", "not-empty"])
def test_legacy_ambiguous_ownership_is_rejected(runner, change):
    import isolated_validation_legacy as legacy
    value = legacy_value(legacy)
    row = local_row(value)
    if change == "candidate":
        value["candidateSha256"] = "e" * 64
    elif change == "unbound":
        value["resources"]["volume"]["id"] = None
    elif change == "cluster":
        row["clusterId"] = validation.RETAINED_CLUSTER
    elif change == "identity":
        row["sessionUser"] = "postgres"
    else:
        row["empty"] = False
    with pytest.raises(legacy.ValidationRejected):
        legacy.legacy_identity(value)
        legacy.verify_local_identity(value, row)


def test_cleanup_candidate_mismatch_rejected_before_removal(runner, monkeypatch, tmp_path):
    import json
    import isolated_validation_docker as adapter
    value = plan()
    bind(value)
    proof = {
        "runId": value["runId"], "candidateSha256": "e" * 64,
        "clusterId": value["clusterId"], "resources": value["resources"],
        "scope": adapter.SCOPE,
    }
    (tmp_path / "cleanup-preflight.json").write_text(json.dumps(proof), encoding="utf-8")
    (tmp_path / "cleanup-journal.json").write_text(
        json.dumps({**proof, "completed": [], "intent": None}), encoding="utf-8")
    monkeypatch.setattr(adapter, "docker", lambda *args: pytest.fail("must not delete"))
    with pytest.raises(adapter.ValidationRejected):
        adapter.cleanup(value, tmp_path / "ownership.json", lambda: None)


@pytest.mark.parametrize("category,expected", [
    ("docker-resource-creation", "DOCKER_RESOURCE_CREATION_FAILED"),
    ("port-publication-missing", "PORT_PUBLICATION_MISSING"),
    ("network-topology", "UNEXPECTED_NETWORK_TOPOLOGY"),
    ("published-loopback", "INVALID_LOOPBACK_BINDING"),
    ("target-connectivity", "TARGET_CONNECTIVITY_FAILED"),
    ("legacy-sql-identity", "OWNERSHIP_ATTESTATION_FAILED"),
])
def test_sanitized_source_owned_reason_codes(runner, category, expected):
    import isolated_validation_docker as adapter
    assert adapter.failure_reason(adapter.ValidationRejected(category), "environment-create") == expected
    assert "private" not in adapter.failure_reason(RuntimeError("password=private"), "cleanup")


def test_r02_canonical_installer_milestones_and_eleven_predicates(runner, monkeypatch):
    from unittest.mock import MagicMock
    import acc01_migrate as installer
    connection = MagicMock()
    connection.exec_driver_sql.return_value.scalar_one.return_value = True
    connection.exec_driver_sql.return_value.one.return_value = (True,) * 11
    connection.execute.return_value.scalar_one.return_value = 0
    connection.execute.return_value.rowcount = 1
    milestones = []
    monkeypatch.setattr(installer, "_upgrade_base",
                        lambda c, target, diagnostic: diagnostic("migration-" + target.replace("_", "-")))
    run = "nexus-val-" + "a" * 32
    result = installer._install_schema(
        connection, database="nexus_val_" + "a" * 32,
        marker="nexus-validation:" + run, task_id=run, cluster_id="7999999999999999999",
        credentials=dict.fromkeys(runner.RUNTIME_ROLES, "unit-only-never-a-real-password"),
        verified=([{"revision": "unit"}], []), diagnostic=milestones.append,
    )
    assert result["revision"] == "acc01_004"
    for required in ("installer-schema-composition", "installer-fresh-database",
                     "installer-fresh-role-set", "installer-runtime-credentials",
                     "migration-s03-001", "migration-s072-001", "migration-fp005-008",
                     "migration-acc01-001", "migration-acc01-004",
                     "installer-attestation-installation", "installer-postconditions"):
        assert required in milestones
    assert milestones[-1] == "installer-postconditions"


def test_r02_python_exception_classification_never_serializes_secret(runner):
    import isolated_validation_diagnostics as diagnostics
    result = diagnostics.classify(TypeError("password=must-not-appear"), "installer-schema-composition",
                                  "active")
    assert result["category"] == "PYTHON_CONTRACT_FAILURE"
    assert "must-not-appear" not in str(result)


def test_r02_sqlstate_preserved(runner):
    import isolated_validation_diagnostics as diagnostics
    class DatabaseFailure(Exception):
        sqlstate = "42501"
    result = diagnostics.classify(DatabaseFailure("hidden"), "migration-acc01-004", "active")
    assert result["sqlstate"] == "42501"
    assert result["category"] == "POSTGRESQL_FAILURE"


def test_r02_primary_failure_survives_rollback_close_and_dispose(runner):
    from unittest.mock import MagicMock
    import isolated_validation_diagnostics as diagnostics
    tracker = diagnostics.Diagnostics()
    engine = MagicMock()
    connection = engine.connect.return_value
    connection.begin.return_value.rollback.side_effect = RuntimeError("private rollback")
    connection.close.side_effect = RuntimeError("private close")
    engine.dispose.side_effect = RuntimeError("private disposal")
    with pytest.raises(TypeError):
        with tracker.begin(engine, "predecessor"):
            tracker.step("installer-runtime-credentials")
            raise TypeError("private primary")
    tracker.dispose(engine)
    assert tracker.primary["step"] == "installer-runtime-credentials"
    assert tracker.primary["category"] == "PYTHON_CONTRACT_FAILURE"
    assert tracker.primary["transaction"] == "indeterminate"
    assert tracker.secondary == [
        "transaction-rollback-failed", "connection-close-failed", "engine-disposal-failed"]
    assert "private" not in str(tracker.primary)


def test_r02_rollback_and_postcommit_classification(runner):
    from unittest.mock import MagicMock
    import isolated_validation_diagnostics as diagnostics
    tracker = diagnostics.Diagnostics()
    with pytest.raises(ValueError):
        with tracker.begin(MagicMock(), "predecessor"):
            tracker.step("installer-schema-composition")
            raise ValueError("private")
    assert tracker.primary["transaction"] == "rolled_back"
    assert diagnostics.classify(
        RuntimeError("private"), "predecessor-committed-observation", "committed"
    )["category"] == "POST_COMMIT_OBSERVATION_FAILURE"


@pytest.mark.parametrize("initialized", [False, True])
def test_r02_cleanup_observation_independent_of_schema_flag(runner, initialized):
    import isolated_validation_observation as observation
    marker = "nexus-validation:nexus-val-" + "a" * 32
    if initialized:
        result = observation.classify_installation(
            marker, list(observation.SCHEMAS), list(observation.ROLES), ["acc01_004"], marker)
        assert result == "INITIALIZED_ACC01_004_COMMITTED"
    else:
        assert observation.classify_installation(None, [], [], [], marker) == "EMPTY_INSTALLATION_NOT_COMMITTED"


def test_r02_partial_installation_is_not_adopted_for_cleanup(runner):
    import isolated_validation_observation as observation
    with pytest.raises(observation.require.__globals__["ValidationRejected"]):
        observation.classify_installation(None, ["identity"], [], [], "expected")


def test_r02_owner_inet_normalization_and_fixture_check_helpers_preserved():
    legacy = (ROOT / "scripts/isolated_validation_legacy.py").read_text("utf-8")
    assert "'clientAddress',host(inet_client_addr())," in legacy
    suite = (ROOT / "scripts/isolated_r02_suite.py").read_text("utf-8")
    assert "organization.valid_identifier(text)," in suite
    assert "organization.valid_timezone(text) TO eaag_s041_coordination" in suite

def test_legacy_attestation_normalizes_inet_client_address():
    from isolated_validation_legacy import SQL

    assert "'clientAddress',host(inet_client_addr())," in SQL
    assert "inet_client_addr()::text" not in SQL

