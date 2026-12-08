"""Slice 01 fake adapters satisfy the reusable subset without PostgreSQL claims."""

import unittest

from eaag_application.organizations.ports import OrganizationScope
from repository_contract import RepositoryContract
from slice_fixtures import ORG_A, ORG_B, create_organization, isolated, prepare_workspace


class MemoryRepositoryContract(RepositoryContract, unittest.TestCase):
    def setUp(self):
        self.composition = isolated()
        self.org = create_organization(self.composition)
        command = prepare_workspace(self.composition, self.org)
        self.workspace = self.composition.service.create_workspace(
            self.org.owner, OrganizationScope(ORG_A), command
        )

    def org_unit(self):
        return self.composition.units.begin(OrganizationScope(ORG_A))

    def other_unit(self):
        return self.composition.units.begin(OrganizationScope(ORG_B))

    def missing_unit(self):
        return self.other_unit()
