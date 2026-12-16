"""Offline profile boundary checks; NOT PostgreSQL integration or parity evidence."""

import unittest
from unittest.mock import patch

from eaag_control_plane.identity_profiles import (
    PersistenceProfile,
    PostgreSQLTarget,
    require_profile,
)
from eaag_control_plane.identity_runtime import create_identity_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue


class Profiles(unittest.TestCase):
    def config(self):
        return RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT)

    def test_memory_requires_no_database_configuration(self):
        self.assertIs(require_profile("controlled-development", "memory"), PersistenceProfile.MEMORY)

    def test_memory_composition_imports_no_persistence_driver(self):
        import builtins

        original = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name.split(".")[0] in {"psycopg", "sqlalchemy", "eaag_persistence"}:
                self.fail("Memory attempted to import PostgreSQL")
            return original(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=guarded):
            app = create_identity_app(self.config(), persistence_profile="memory")
            app.service.close()

    def test_postgresql_requires_explicit_configuration(self):
        with self.assertRaises(InvalidValue):
            create_identity_app(self.config(), persistence_profile="postgresql")

    def test_invalid_profile_rejected_before_memory_composition(self):
        with patch("eaag_control_plane.identity_runtime.compose") as memory:
            with self.assertRaises(InvalidValue):
                create_identity_app(self.config(), persistence_profile="automatic")
            memory.assert_not_called()

    def test_postgresql_security_gap_has_no_memory_fallback_or_resources(self):
        with patch("eaag_control_plane.identity_runtime.compose") as memory:
            with self.assertRaises(DependencyUnavailable):
                create_identity_app(
                    self.config(), persistence_profile="postgresql",
                    postgresql_target=PostgreSQLTarget(55484),
                )
            memory.assert_not_called()

    def test_production_denied_for_both_profiles(self):
        for profile in PersistenceProfile:
            with self.assertRaises(AuthorizationDenied):
                require_profile("production", profile, PostgreSQLTarget(55484))

    def test_secret_like_invalid_profile_not_reflected(self):
        secret = "postgresql://user:DO-NOT-REFLECT@private/db"
        with self.assertRaises(InvalidValue) as caught:
            require_profile("controlled-development", secret)
        self.assertNotIn(secret, str(caught.exception))

    def test_no_false_readiness_when_postgresql_unavailable(self):
        with self.assertRaises(DependencyUnavailable):
            create_identity_app(
                self.config(), persistence_profile="postgresql",
                postgresql_target=PostgreSQLTarget(55484),
            )

    def test_historical_target_and_privileged_role_rejected(self):
        for values in (
            {"database": "eaag_slice02_test"}, {"role": "postgres"},
            {"host": "localhost"}, {"port": 8765},
        ):
            with self.assertRaises(InvalidValue):
                PostgreSQLTarget(**{"port": 55484, **values})

    def test_memory_rejects_accidental_database_configuration(self):
        with self.assertRaises(InvalidValue):
            require_profile("controlled-development", "memory", PostgreSQLTarget(55484))
