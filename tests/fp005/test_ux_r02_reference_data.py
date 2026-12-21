"""R02 reference metadata tests; pure source-authored checks, Owner executes."""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfoNotFoundError

from eaag_application.reference_data import TIMEZONE_IDS, TIMEZONE_VERSION, timezone_dataset
from eaag_domain.errors import DependencyUnavailable, InvalidValue


class TimezoneReferenceData(unittest.TestCase):
    def test_versioned_identifiers_are_unique_and_sorted(self):
        self.assertEqual(TIMEZONE_VERSION, "iana-zone1970-2025b+UTC-v1")
        self.assertEqual(TIMEZONE_IDS, tuple(sorted(set(TIMEZONE_IDS))))
        self.assertIn("UTC", TIMEZONE_IDS)
        self.assertIn("Asia/Tehran", TIMEZONE_IDS)
        self.assertIn("America/Coyhaique", TIMEZONE_IDS)

    def test_offsets_are_date_specific_not_fixed_in_catalogue(self):
        winter = timezone_dataset(datetime(2026, 1, 15, tzinfo=timezone.utc))
        summer = timezone_dataset(datetime(2026, 7, 15, tzinfo=timezone.utc))
        winter_offsets = {item["id"]: item["offsetSeconds"] for item in winter["items"]}
        summer_offsets = {item["id"]: item["offsetSeconds"] for item in summer["items"]}
        self.assertEqual(winter_offsets["UTC"], 0)
        self.assertEqual(summer_offsets["UTC"], 0)
        self.assertEqual(winter_offsets["America/New_York"], -18000)
        self.assertEqual(summer_offsets["America/New_York"], -14400)
        self.assertEqual(winter_offsets["Asia/Tehran"], 12600)
        self.assertEqual(summer_offsets["Asia/Tehran"], 12600)

    def test_naive_and_out_of_bound_instants_are_rejected(self):
        for value in (None, "2026-01-01", datetime(2026, 1, 1),
                      datetime(1899, 1, 1, tzinfo=timezone.utc),
                      datetime(2101, 1, 1, tzinfo=timezone.utc)):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                timezone_dataset(value)

    def test_missing_runtime_rules_fail_closed_without_rewriting_ids(self):
        before = TIMEZONE_IDS
        with patch("eaag_application.reference_data.ZoneInfo", side_effect=ZoneInfoNotFoundError("missing")):
            with self.assertRaises(DependencyUnavailable):
                timezone_dataset(datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(TIMEZONE_IDS, before)
