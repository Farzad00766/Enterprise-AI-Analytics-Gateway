"""Committed synthetic session prerequisite for the two isolated Policy cases only."""

import os
from datetime import timedelta
from uuid import uuid4

import test_context_postgresql as context_pg
from eaag_application.context.service import ContextResolver, DenyDelegation
from eaag_application.identity.session_ports import SessionInputs
from eaag_domain.context import ScopeSelector
from eaag_domain.identity import AccountStatus, AuthenticationContext, Session
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.context_read import ContextReadStore
from slice0726_execution import POLICY_IDS
from slice0726_target import current_target


def prepare(case):
    target = current_target()
    if case.id() not in POLICY_IDS or os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
        raise ValueError("isolated-policy-fixture-authority-required")
    for key in ("identity", "context", "coordination", "platform"):
        if case.engines[key].url != target.connection(key).parsed():
            raise ValueError("isolated-policy-fixture-target-mismatch")
    # Identities are created here, not accepted from a caller or borrowed from retained rows.
    run = uuid4().hex
    case.alice = PrincipalReference("policy-owner-" + run, PrincipalType.HUMAN_USER)
    case.bob = PrincipalReference("policy-member-" + run, PrincipalType.HUMAN_USER)
    case.case = context_pg.ContextPostgresTests()
    case.case._testMethodName = case._testMethodName
    fixture = context_pg.fixtures.CoordinationPostgresTests()
    fixture._testMethodName = case._testMethodName
    fixture.engines = case.engines
    case.case.fixture = fixture
    case.case.engine = case.engines["context"]
    fixture.seed(run, case.alice, case.bob)
    fixture.setup_coverage(alice=case.alice, bob=case.bob)
    token = fixture.tokens.new()
    with fixture.identity.begin() as tx:
        principal = tx.principal(case.bob.principal_id)
        credential = tx.credential(case.bob.principal_id)
        if (
            principal is None
            or principal.reference != case.bob
            or principal.status is not AccountStatus.ACTIVE
            or credential is None
            or credential.principal_id != case.bob.principal_id
            or credential.revoked
        ):
            raise ValueError("synthetic-session-prerequisite-failed")
        now = tx.run("SELECT transaction_timestamp()").scalar_one()
        context = AuthenticationContext(
            "eaag-local-isolated",
            case.bob.principal_id,
            fixture.tokens.identifier(),
            now,
            now + timedelta(hours=1),
            ("password",),
            "single-factor",
        )
        tx.add_session(
            Session(
                case.bob.principal_id,
                context,
                fixture.tokens.digest(token),
                credential.version,
                now + timedelta(minutes=15),
            )
        )
        tx.commit_isolated()
    fixture.clock = type("Clock", (), {"now": lambda _: now})()
    case.case.inputs = SessionInputs(fixture.tokens)
    case.case.proof = case.case.inputs.bind(token)
    case.case.store = ContextReadStore(case.case.engine, case.case.inputs)
    case.case.resolver = ContextResolver(
        case.case.store, fixture.clock, fixture.tokens, DenyDelegation()
    )
    case.case.selector = ScopeSelector(fixture.scope)
