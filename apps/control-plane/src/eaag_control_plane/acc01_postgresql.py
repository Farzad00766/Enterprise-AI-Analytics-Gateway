"""Concrete, explicit ACC-01 demo composition; no engines/connections on import."""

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
        "step": stage,
        "stage": stage,
        "category": category,
        "sqlstate": safe_sqlstate(primary),
        "transaction": "not_started",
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
            # Raw DBAPI execution in AUTOCOMMIT must not trigger SQLAlchemy
            # autobegin; the session advisory lock precedes the SSI snapshot.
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


def create_demo_postgresql_app(config, *, identity_url, management_url, operator_url,
                               task_id, cluster_id, operator, initial_administrator):
    from eaag_persistence.acc01_management import (
        DemoIdentityStore, PostgreSQLManagementStore, TrustedManagementIssuer,
    )
    from eaag_persistence.acc01_target import (
        DEMO_DATABASE, DEMO_PORT, UX_R02_REVISION, DemoTargetVerifier,
    )
    from eaag_persistence.fp005_management_composition import FP005ManagementComposition
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool

    verifier = DemoTargetVerifier(DEMO_PORT, UX_R02_REVISION, task_id, cluster_id)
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
            # Session lock BEFORE the SSI snapshot. NullPool discards the
            # physical connection (and session lock) on all close paths.
            return _prepare_management_connection(connection)

        composition = FP005ManagementComposition(
            management_connection_factory=management_connection,
            operator_connection_factory=operator_engine.connect, verifier=verifier,
        )
        issuer = TrustedManagementIssuer(
            composition, operator=operator, initial_administrator=initial_administrator,
        )

        def factory(service, policy, tokens, clock):
            def readiness():
                with management_engine.connect() as connection:
                    verifier.verify_management_profile(connection)
                # Check the dedicated issuer credential as well, without issuing
                # an approval or connecting as an owner/provisioner.
                with operator_engine.connect() as connection:
                    row = connection.exec_driver_sql(
                        "SELECT current_database(),session_user,current_user,"
                        "current_setting('transaction_isolation')"
                    ).one()
                    if tuple(row) != (
                        verifier.database, "eaag_fp005_operator",
                        "eaag_fp005_operator", "serializable",
                    ):
                        return False
                    verifier._attest(connection)
                return True

            def close():
                management_engine.dispose()
                operator_engine.dispose()

            return PostgreSQLManagementStore(
                service, policy, tokens, clock, issuer=issuer, composition=composition,
                readiness=readiness, close=close,
            )

        return create_durable_management_app(
            config, DurableManagementBindings(DemoIdentityStore(identity_engine, verifier), factory),
        )
    except BaseException:
        for value in engines:
            try:
                value.dispose()
            except BaseException:
                pass
        raise
