"""Negative SQL-root composition checks; no connections or runtime claims."""

import unittest
from types import SimpleNamespace

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore, BorrowedIdentityParticipant


class PostgreSQLRootBoundaries(unittest.TestCase):
    def test_explicit_successor_verifier_required(self):
        with self.assertRaises(InvalidValue):
            PostgreSQLIdentityManagementStore(None, None, None, None, engine=None, verifier=object())

    def test_endpoint_denial_precedes_connection(self):
        class Verifier:
            def verify_iam_on(self, connection):
                raise AssertionError("must not connect")
            def require_iam_endpoint(self, url):
                raise AuthorizationDenied("wrong execution identity")
        with self.assertRaises(AuthorizationDenied):
            PostgreSQLIdentityManagementStore(None, None, None, None,
                engine=SimpleNamespace(url=object()), verifier=Verifier())

    def test_missing_successor_capabilities_never_fall_back_to_memory(self):
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *error): return None
        class Engine:
            url = object()
            def connect(self): return Connection()
        class Verifier:
            def require_iam_endpoint(self, url): return None
            def verify_iam_on(self, connection):
                raise DependencyUnavailable("capability missing")
        owner = PostgreSQLIdentityManagementStore(None, None, None, None,
            engine=Engine(), verifier=Verifier())
        self.assertFalse(owner.runtime_ready())
        self.assertEqual(owner.persistence_profile, "postgresql")

    def test_borrowed_identity_cannot_commit_independently(self):
        participant = object.__new__(BorrowedIdentityParticipant)
        with self.assertRaises(AuthorizationDenied):
            participant.commit_isolated()
