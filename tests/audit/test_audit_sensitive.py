"""Sensitive-data exclusion tests: typed allowlist, canary rejection, no secret in mapping."""

import json
import unittest
from dataclasses import replace

from audit_fixtures import event
from eaag_application.audit.mapping import audit_event_contract
from eaag_domain.audit import SENSITIVE_CANARY, ActorResolution, EventType, Outcome
from eaag_domain.errors import InvalidValue


class SensitiveDataTests(unittest.TestCase):
    def test_canonical_mapping_contains_no_secret_shapes(self):
        mapped = json.dumps(audit_event_contract(event()))
        self.assertNotIn("password", mapped)
        self.assertNotIn("verifier", mapped)
        self.assertNotIn("token", mapped)
        self.assertNotIn("digest", mapped)
        self.assertNotIn("secret", mapped)
        self.assertNotIn(SENSITIVE_CANARY, mapped)

    def test_free_text_fields_reject_canary(self):
        for changes in (
            {"reason_code": SENSITIVE_CANARY},
            {"classification": SENSITIVE_CANARY},
            {"action": SENSITIVE_CANARY},
        ):
            with self.subTest(changes=tuple(changes)), self.assertRaises(InvalidValue):
                replace(event(), **changes)

    def test_redacted_metadata_is_strictly_typed(self):
        # No arbitrary key/value smuggling: unknown metadata fields are not representable.
        with self.assertRaises(InvalidValue):
            replace(event(), redacted_metadata={"password": "secret"})

    def test_unresolved_authentication_denial_has_no_principal_or_secret(self):
        value = event(
            event_type=EventType.AUTHENTICATION,
            outcome=Outcome.DENIED,
            principal=None,
            actor_resolution=ActorResolution.UNRESOLVED,
        )
        mapped = audit_event_contract(value)
        self.assertNotIn("principal", mapped)
        self.assertNotIn("secret", json.dumps(mapped))
