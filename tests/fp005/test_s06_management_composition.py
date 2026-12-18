"""Source-only DI/activation guard tests for FP005 management composition."""

from types import SimpleNamespace

import pytest
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_persistence.fp005_management_composition import FP005ManagementComposition


def test_di_requires_explicit_factories_and_remains_unactivated():
    with pytest.raises(InvalidValue):
        FP005ManagementComposition(
            management_connection_factory=None,
            operator_connection_factory=lambda: None,
        )
    composition = FP005ManagementComposition(
        management_connection_factory=lambda: None,
        operator_connection_factory=lambda: None,
        verifier=SimpleNamespace(),
    )
    assert composition.production_allowed is False
    assert composition.s07_activated is False
    composition.s07_activated = True
    with pytest.raises(AuthorizationDenied):
        composition.execute(lambda _adapter: True)
    with pytest.raises(AuthorizationDenied):
        composition.issue(object())


def test_composition_delegates_execution_to_installed_executor():
    calls = []
    composition = FP005ManagementComposition(
        management_connection_factory=lambda: None,
        operator_connection_factory=lambda: None,
        verifier=SimpleNamespace(),
    )
    composition._executor = SimpleNamespace(run=lambda operation: calls.append(operation))
    marker = object()
    composition.execute(marker)
    assert calls == [marker]
