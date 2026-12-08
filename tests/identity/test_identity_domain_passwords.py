"""Real Argon2id and pure-domain evidence; no password/verifier values in output."""

import json
import os
import time
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
from pathlib import Path

from eaag_application.identity.service import PasswordPolicy
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.identity import (
    AccountStatus,
    AuthenticatedIdentity,
    AuthenticationContext,
    ExternalIdentityReference,
    Principal,
    SecretText,
)
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.security import Argon2Passwords, OpaqueTokens
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from slice_fixtures import AT

ROOT = Path(__file__).resolve().parents[2]


class IdentityDomainTests(unittest.TestCase):
    def principal(self):
        return Principal(
            PrincipalReference("person-a", PrincipalType.HUMAN_USER),
            ResourceName("Same name"),
            AccountStatus.ACTIVE,
            ConcurrencyVersion(1),
        )

    def test_valid_principal_immutable_identity(self):
        value = self.principal()
        value.require_active(human=True)
        with self.assertRaises(FrozenInstanceError):
            value.reference = PrincipalReference("person-b", PrincipalType.HUMAN_USER)

    def test_invalid_identity_and_type(self):
        for value in ("", "UPPER", "principal\n"):
            with self.assertRaises(InvalidValue):
                PrincipalReference(value, PrincipalType.HUMAN_USER)
        with self.assertRaises(InvalidValue):
            replace(self.principal(), status="unknown")

    def test_disable_denies_and_has_no_membership(self):
        value = self.principal().disable(ConcurrencyVersion(1))
        with self.assertRaises(AuthorizationDenied):
            value.require_active()
        self.assertFalse(hasattr(value, "roles"))
        self.assertFalse(hasattr(value, "organization_id"))

    def test_nonhuman_cannot_use_local_human_auth(self):
        for kind in PrincipalType:
            value = replace(self.principal(), reference=PrincipalReference("synthetic", kind))
            if kind is not PrincipalType.HUMAN_USER:
                with self.assertRaises(AuthorizationDenied):
                    value.require_active(human=True)

    def test_external_mapping_is_issuer_subject_not_email(self):
        a = ExternalIdentityReference("issuer-a", "stable-subject")
        b = ExternalIdentityReference("issuer-b", "stable-subject")
        self.assertNotEqual(a, b)
        with self.assertRaises(InvalidValue):
            ExternalIdentityReference("", "subject")

    def test_context_and_principal_canonical_mapping(self):
        from eaag_application.identity.mapping import identity_to_contract, principal_to_contract

        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        registry = Registry().with_resource(schema["$id"], Resource.from_contents(schema))
        context = AuthenticationContext(
            "local",
            "person-a",
            "session-a",
            AT,
            AT + timedelta(hours=1),
            ("password",),
            "single-factor",
        )
        for name, value in (
            ("Principal", principal_to_contract(self.principal())),
            (
                "AuthenticatedIdentity",
                identity_to_contract(AuthenticatedIdentity(self.principal().reference, context)),
            ),
        ):
            Draft202012Validator(
                {"$ref": schema["$id"] + "#/$defs/" + name}, registry=registry
            ).validate(value)
        with self.assertRaises(InvalidValue):
            replace(context, expires_at=AT)


class PasswordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = Argon2Passwords()

    def setUp(self):
        self.password = OpaqueTokens().new()

    def test_real_hash_verify_and_wrong_password(self):
        start = time.perf_counter()
        verifier = self.adapter.hash(self.password)
        self.assertTrue(self.adapter.verify(verifier, self.password))
        self.assertFalse(self.adapter.verify(verifier, OpaqueTokens().new()))
        (
            ROOT
            / os.environ.get(
                "EAAG_PASSWORD_BENCHMARK_OUTPUT", "docs/slice-03-password-benchmark.json"
            )
        ).write_text(
            json.dumps(
                {
                    "scope": "One hash/two verifies; local measurement, not production calibration",
                    "algorithm": "Argon2id",
                    "memoryKiB": 19456,
                    "timeCost": 2,
                    "parallelism": 1,
                    "elapsedSeconds": time.perf_counter() - start,
                    "passwordsOrVerifiersExported": False,
                },
                indent=2,
            )
            + "\n"
        )

    def test_unique_salts_and_redacted_representations(self):
        first, second = self.adapter.hash(self.password), self.adapter.hash(self.password)
        self.assertFalse(first.value == second.value)
        self.assertFalse(self.password.value in repr(self.password))
        self.assertFalse(first.value in repr(first))

    def test_no_truncation_maximum_and_unicode(self):
        value = SecretText(chr(945) * 40)
        verifier = self.adapter.hash(value)
        self.assertTrue(self.adapter.verify(verifier, value))
        self.assertFalse(self.adapter.verify(verifier, SecretText(value.value + chr(946))))
        with self.assertRaises(InvalidValue):
            self.adapter.hash(SecretText(chr(945) * 513))

    def test_invalid_verifier_and_parameter_abuse_denied(self):
        self.assertFalse(self.adapter.verify(SecretText("not-a-verifier"), self.password))
        verifier = self.adapter.hash(self.password)
        bad = SecretText(verifier.value.replace("m=19456", "m=999999999"))
        self.assertFalse(self.adapter.verify(bad, self.password))

    def test_upgrade_weak_verifier_without_downgrade(self):
        from argon2 import PasswordHasher, Type

        old = SecretText(
            PasswordHasher(
                time_cost=1, memory_cost=8192, parallelism=1, hash_len=32, salt_len=16, type=Type.ID
            ).hash(self.password.value)
        )
        self.assertTrue(self.adapter.verify(old, self.password))
        self.assertTrue(self.adapter.needs_rehash(old))
        self.assertFalse(self.adapter.needs_rehash(self.adapter.hash(self.password)))

    def test_policy_requires_offline_screening(self):
        with self.assertRaises(InvalidValue):
            PasswordPolicy(frozenset())
        policy = PasswordPolicy(frozenset({self.password.value}))
        with self.assertRaises(InvalidValue):
            policy.require(self.password)
        with self.assertRaises(InvalidValue):
            policy.require(SecretText(chr(65) * 14))

    def test_tokens_are_random_digests_not_raw_tokens(self):
        tokens = OpaqueTokens()
        first, second = tokens.new(), tokens.new()
        self.assertFalse(first.value == second.value)
        self.assertEqual(len(tokens.digest(first)), 64)
        self.assertFalse(first.value in tokens.digest(first))
        with self.assertRaises(AuthorizationDenied):
            tokens.digest(SecretText("bad-format"))

    def test_new_identity_identifier_contracts_reject_terminal_newline(self):
        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        for definition, field in (
            ("Principal", "principalId"),
            ("AuthenticationContext", "sessionId"),
        ):
            validator = Draft202012Validator(schema["$defs"][definition]["properties"][field])
            self.assertFalse(validator.is_valid("synthetic\n"))
