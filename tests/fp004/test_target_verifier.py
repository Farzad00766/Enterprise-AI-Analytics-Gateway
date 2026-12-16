"""Target-verifier test doubles only; no PostgreSQL connection or driver import."""

import unittest
from types import SimpleNamespace

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_persistence.fp004_target import (
    BASE_REVISION,
    DATABASE,
    MARKER,
    ROLE,
    SERVER_VERSION,
    FP004TargetVerifier,
)


class Result:
    def __init__(self, value):
        self.value = value

    def one(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.value


class Probe:
    def __init__(self, identity=None, revision=None, safe=None, capabilities=None):
        self.responses = [
            identity or (DATABASE, ROLE, ROLE, SERVER_VERSION, MARKER),
            revision if revision is not None else [BASE_REVISION],
            safe if safe is not None else (True, True, True),
            capabilities if capabilities is not None else (True, True),
        ]
        self.calls = []

    def exec_driver_sql(self, sql):
        self.calls.append(sql)
        return Result(self.responses.pop(0))


class TargetVerifier(unittest.TestCase):
    def setUp(self):
        self.verifier = FP004TargetVerifier(55484)

    def test_exact_base_identity_and_capabilities(self):
        probe = Probe()
        self.verifier.verify_on(probe)
        self.assertEqual(len(probe.calls), 4)

    def test_wrong_database_marker_role_version_stop_before_ledger_query(self):
        correct = [DATABASE, ROLE, ROLE, SERVER_VERSION, MARKER]
        for index, value in (
            (0, "eaag_slice02_test"), (1, "postgres"), (2, "postgres"),
            (3, 170006), (4, "historical-marker"),
        ):
            identity = correct.copy()
            identity[index] = value
            probe = Probe(identity=tuple(identity))
            with self.assertRaises(AuthorizationDenied):
                self.verifier.verify_on(probe)
            self.assertEqual(len(probe.calls), 1)

    def test_wrong_or_multiple_revisions_denied(self):
        for revision in ([], ["s064_001"], [BASE_REVISION, "foreign"]):
            with self.assertRaises(AuthorizationDenied):
                self.verifier.verify_on(Probe(revision=revision))

    def test_unsafe_role_and_missing_capability_denied(self):
        for position in range(3):
            safe = [True, True, True]
            safe[position] = False
            with self.assertRaises(AuthorizationDenied):
                self.verifier.verify_on(Probe(safe=tuple(safe)))
        with self.assertRaises(AuthorizationDenied):
            self.verifier.verify_on(Probe(capabilities=(True, False)))

    def test_driver_error_is_sanitized(self):
        class Broken:
            def exec_driver_sql(self, _):
                raise RuntimeError("sensitive-password-or-dsn")

        with self.assertRaises(DependencyUnavailable) as caught:
            self.verifier.verify_on(Broken())
        self.assertNotIn("sensitive", str(caught.exception))

    def test_endpoint_exact_numeric_loopback_restricted_role(self):
        values = dict(
            drivername="postgresql+psycopg", host="127.0.0.1", port=55484,
            database=DATABASE, username=ROLE, query={},
        )
        self.verifier.require_endpoint(SimpleNamespace(**values))
        for key, value in (
            ("host", "localhost"), ("database", "eaag_slice02_test"),
            ("port", 55432), ("username", "postgres"), ("query", {"sslmode": "disable"}),
        ):
            with self.assertRaises(AuthorizationDenied):
                self.verifier.require_endpoint(SimpleNamespace(**{**values, key: value}))
