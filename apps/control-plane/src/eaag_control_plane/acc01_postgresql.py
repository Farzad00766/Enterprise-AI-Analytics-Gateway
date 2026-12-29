"""Concrete explicit ACC-01 demo and VAL-AD-001 isolated compositions.

No engines/connections on import. The demo profile remains strict and unchanged;
the isolated profile requires its own positively attested VAL-AD-001 target.
"""
from pathlib import Path

from eaag_domain.errors import (
    AuthorizationDenied, DependencyUnavailable, DomainError, InvalidValue,
)
from eaag_domain.values import PrincipalReference, PrincipalType

from eaag_control_plane.management_composition import (
    DurableManagementBindings, create_durable_management_app,
)


def role_url(role, password):
    from eaag_persistence.acc01_target import make_role_url

    return make_role_url(role, password)


def _management_connection_failure(primary, stage, category):
    from eaag_persistence.acc01_diagnostics import safe_sqlstate

    if isinstance(primary, DomainError):
        failure = primary
    else:
        failure = DependencyUnavailable("Durable management connection unavailable")
    failure.diagnostic = {
        "step": stage, "stage": stage, "category": category,
        "sqlstate": safe_sqlstate(primary), "transaction": "not_started",
    }
    failure.acc01_diagnostic_logged = True
    return failure


def _prepare_management_connection(connection):
    from eaag_persistence.acc01_diagnostics import classify_failure, report_failure

    stage = "configure_autocommit"
    try:
        connection.execution_options(isolation_level="AUTOCOMMIT")
        stage = "acquire_session_advisory_lock"
        wrapper = getattr(connection, "connection", None)
        driver = getattr(wrapper, "driver_connection", None)
        if driver is None:
            raise DependencyUnavailable("Dedicated DBAPI management connection required")
        with driver.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(310016)")
            cursor.fetchone()
        stage = "configure_serializable"
        connection.execution_options(isolation_level="SERIALIZABLE")
        return connection
    except Exception as error:
        primary = error
        category = (
            "persistence_failure" if stage == "configure_autocommit"
            else "coordination_configuration" if stage == "configure_serializable"
            else classify_failure(primary)
        )
        cleanup_failures = []
        try:
            connection.invalidate()
        except Exception as cleanup_error:
            cleanup_failures.append(cleanup_error)
        try:
            connection.close()
        except Exception as cleanup_error:
            cleanup_failures.append(cleanup_error)
        report_failure(
            stage=stage, error=primary, category=category,
            transaction_outcome="not_started", cleanup_failures=cleanup_failures,
        )
        raise _management_connection_failure(primary, stage, category) from None
    except BaseException:
        try:
            connection.invalidate()
        except BaseException:
            pass
        try:
            connection.close()
        except BaseException:
            pass
        raise


def _compose_postgresql_app(config, *, identity_url, management_url, operator_url,
                            identity_verifier, management_verifier, iam_verifier,
                            operator, initial_administrator):
    from eaag_persistence.acc01_management import (
        DemoIdentityStore, PostgreSQLManagementStore, TrustedManagementIssuer,
    )
    from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore
    from eaag_persistence.fp005_management_composition import FP005ManagementComposition
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool

    if (
        not isinstance(operator, PrincipalReference)
        or not isinstance(initial_administrator, PrincipalReference)
        or operator.principal_type is not PrincipalType.HUMAN_USER
        or initial_administrator.principal_type is not PrincipalType.HUMAN_USER
        or operator == initial_administrator
    ):
        raise InvalidValue("Distinct configured human operator/administrator required")
    engines = []
    try:
        def engine(url, isolation):
            value = create_engine(
                url, isolation_level=isolation.upper(), poolclass=NullPool,
                echo=False, hide_parameters=True,
                connect_args={"connect_timeout": 3, "options": "-c statement_timeout=4000 -c lock_timeout=3000"},
            )
            engines.append(value)
            return value

        identity_engine = engine(identity_url, "READ COMMITTED")
        management_engine = engine(management_url, "SERIALIZABLE")
        operator_engine = engine(operator_url, "SERIALIZABLE")

        def management_connection():
            try:
                connection = management_engine.connect()
            except Exception as error:
                from eaag_persistence.acc01_diagnostics import report_failure
                report_failure(
                    stage="acquire_connection", error=error,
                    category="persistence_failure", transaction_outcome="not_started",
                )
                raise _management_connection_failure(
                    error, "acquire_connection", "persistence_failure",
                ) from None
            return _prepare_management_connection(connection)

        composition = FP005ManagementComposition(
            management_connection_factory=management_connection,
            operator_connection_factory=operator_engine.connect,
            verifier=management_verifier,
        )
        issuer = TrustedManagementIssuer(
            composition, operator=operator, initial_administrator=initial_administrator,
        )

        def factory(service, policy, tokens, clock):
            def readiness():
                with management_engine.connect() as connection:
                    management_verifier.verify_management_profile(connection)
                with operator_engine.connect() as connection:
                    row = connection.exec_driver_sql(
                        "SELECT current_database(),session_user,current_user,"
                        "current_setting('transaction_isolation')"
                    ).one()
                    if tuple(row) != (
                        management_verifier.database, "eaag_fp005_operator",
                        "eaag_fp005_operator", "serializable",
                    ):
                        return False
                    management_verifier._attest(connection)
                return True

            def close():
                management_engine.dispose()
                operator_engine.dispose()

            return PostgreSQLManagementStore(
                service, policy, tokens, clock, issuer=issuer, composition=composition,
                readiness=readiness, close=close,
            )

        def iam_factory(service, policy, tokens, clock):
            return PostgreSQLIdentityManagementStore(
                service, policy, tokens, clock, engine=management_engine, verifier=iam_verifier,
            )

        host = create_durable_management_app(
            config, DurableManagementBindings(
                DemoIdentityStore(identity_engine, identity_verifier), factory, iam_factory,
            ),
        )
        from eaag_control_plane.iam_operator import IamP01OperatorProvisioner
        from eaag_identity_adapters.security import OpaqueTokens

        host.iam_operator = IamP01OperatorProvisioner(
            operator_engine.connect, operator, OpaqueTokens(), host.service.clock,
        )
        return host
    except BaseException:
        for value in engines:
            try:
                value.dispose()
            except BaseException:
                pass
        raise


def create_demo_postgresql_app(config, *, identity_url, management_url, operator_url,
                               task_id, cluster_id, operator, initial_administrator):
    from eaag_persistence.acc01_target import (
        DEMO_DATABASE, DEMO_PORT, IAM_P01_REVISION, DemoTargetVerifier,
        IamP01TargetVerifier,
    )

    verifier = DemoTargetVerifier(DEMO_PORT, IAM_P01_REVISION, task_id, cluster_id)
    iam_verifier = IamP01TargetVerifier(DEMO_PORT, IAM_P01_REVISION, task_id, cluster_id)
    verifier.require_endpoint(identity_url)
    for url, role in (
        (management_url, "eaag_fp005_management"), (operator_url, "eaag_fp005_operator"),
    ):
        if (
            url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.port != DEMO_PORT or url.database != DEMO_DATABASE
            or url.username != role or url.query
        ):
            raise AuthorizationDenied("Dedicated ACC-01 role/endpoint required")
    return _compose_postgresql_app(
        config, identity_url=identity_url, management_url=management_url,
        operator_url=operator_url, identity_verifier=verifier,
        management_verifier=verifier, iam_verifier=iam_verifier,
        operator=operator, initial_administrator=initial_administrator,
    )


def _read_secret_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise AuthorizationDenied("Isolated runtime credential file unavailable")
    value = path.read_text("utf-8").strip()
    if not 24 <= len(value) <= 256 or any(char in value for char in "\x00\r\n"):
        raise AuthorizationDenied("Isolated runtime credential format invalid")
    return value


def create_isolated_postgresql_app(config, *, attestation, credentials_directory,
                                   operator, initial_administrator):
    """Explicit VAL-AD-001 isolated durable app; never falls back to Memory/demo."""
    from eaag_persistence.iam_isolated_target import IsolatedTargetVerifier
    from sqlalchemy import URL

    verifier = IsolatedTargetVerifier(attestation)
    directory = Path(credentials_directory)
    if directory.is_symlink() or not directory.is_dir():
        raise AuthorizationDenied("Explicit isolated credentials directory required")
    def url(role):
        return URL.create(
            "postgresql+psycopg", username=role,
            password=_read_secret_file(directory / role), host="127.0.0.1",
            port=verifier.port, database=verifier.database,
        )
    identity_url = url("eaag_s03_identity")
    management_url = url("eaag_fp005_management")
    operator_url = url("eaag_fp005_operator")
    verifier.require_endpoint(identity_url)
    verifier.require_management_endpoint(management_url)
    verifier.require_operator_endpoint(operator_url)
    return _compose_postgresql_app(
        config, identity_url=identity_url, management_url=management_url,
        operator_url=operator_url, identity_verifier=verifier,
        management_verifier=verifier, iam_verifier=verifier,
        operator=operator, initial_administrator=initial_administrator,
    )
