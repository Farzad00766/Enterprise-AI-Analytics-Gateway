"""ACC-01-ORG durable hierarchy probe source/helper regressions.

No network, Docker, database or runtime process is used; only temporary files,
source inspection and synthetic sanitized helpers.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import acc01_org_probe as probe
import acc01_durable_probe as base

ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "acc01-" + "c" * 32
CHECKPOINT = {
    "schemaVersion": "acc01-org-checkpoint-v1",
    "taskId": TASK_ID,
    "organizationId": "org-a",
    "organizationName": f"ACC-01-ORG {TASK_ID}",
    "organizationVersion": 3,
    "defaultWorkspaceId": "ws-default",
    "defaultWorkspaceVersion": 2,
    "childWorkspaceId": "ws-child",
    "childWorkspaceName": "Hierarchy Child Workspace",
    "rootWorkspaceId": "ws-root",
    "rootWorkspaceName": "Hierarchy Root Workspace",
    "otherOrganizationId": "org-b",
}


def _resource(workspace):
    value = {
        "organizationId": "org-a",
        "name": "Resource",
        "status": "active",
        "version": 1,
        "createdAt": "2026-12-19T00:00:00Z",
        "updatedAt": "2026-12-19T00:00:00Z",
        "effectiveStatus": "active",
        "blockingReason": None,
        "settings": (
            {"businessTimezone": None, "policyRefs": []}
            if workspace else {
                "businessTimezone": "UTC", "locale": "en",
                "retentionPolicyRef": None, "localityPolicyRef": None,
            }
        ),
    }
    if workspace:
        value.update({
            "workspaceId": "ws-a", "parentId": None,
            "path": [{"workspaceId": "ws-a", "name": "Resource"}],
            "pathRestricted": False,
        })
    return value


class OrgProbeContracts(unittest.TestCase):
    def test_checkpoint_validation_write_exclusivity_and_tamper_rejection(self):
        with patch.dict(os.environ, {"NEXUS_DEMO_TASK_ID": TASK_ID}):
            with tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / "checkpoint.json"
                probe._write_checkpoint(path, CHECKPOINT)
                self.assertEqual(probe._load_checkpoint(path), CHECKPOINT)
                with self.assertRaises(base.ProbeFailure) as caught:
                    probe._write_checkpoint(path, CHECKPOINT)
                self.assertEqual(caught.exception.category, "checkpoint_invalid")
                for field, value in (
                    ("schemaVersion", "wrong"),
                    ("taskId", "acc01-" + "d" * 32),
                    ("childWorkspaceId", "Bad ID"),
                    ("defaultWorkspaceVersion", 0),
                    ("organizationName", 42),
                ):
                    bad = dict(CHECKPOINT)
                    bad[field] = value
                    target = Path(temporary) / ("bad-" + field + ".json")
                    target.write_text(json.dumps(bad), encoding="utf-8")
                    with self.assertRaises(base.ProbeFailure) as error:
                        probe._load_checkpoint(target)
                    self.assertEqual(error.exception.category, "checkpoint_invalid")

    def test_hierarchy_resource_requires_new_fields_when_workspace(self):
        self.assertEqual(
            probe._hierarchy_resource(_resource(workspace=True), workspace=True)["effectiveStatus"],
            "active",
        )
        self.assertEqual(
            probe._hierarchy_resource(_resource(workspace=False), workspace=False)["effectiveStatus"],
            "active",
        )
        missing = _resource(workspace=True)
        missing.pop("path")
        with self.assertRaises(base.ProbeFailure) as caught:
            probe._hierarchy_resource(missing, workspace=True)
        self.assertEqual(caught.exception.category, "contract_mismatch")

    def test_probe_and_workflow_sources_preserve_boundaries(self):
        probe_source = (ROOT / "scripts/acc01_org_probe.py").read_text("utf-8")
        for token in (
            "DURABLE_HIERARCHY_JOURNEY_VERIFIED",
            "DURABLE_HIERARCHY_RESTART_VERIFIED",
            "workspace.child.create", "workspace.child.read",
            "workspace.hidden.read_denied", "workspace.grandchild.denial",
            "management.actions.child", "restart.child.read",
            "organization.suspend", "workspace.suspend",
            "workspace.reparent.denied", "isolation.owner_pair",
            "read_secret_input", "administratorId",
        ):
            self.assertIn(token, probe_source)
        self.assertNotIn("localhost", probe_source)
        self.assertNotIn("0.0.0.0", probe_source)
        self.assertNotIn("NEXUS_DEMO_PASSWORD", probe_source)
        script = (ROOT / "scripts/acc01-org-owner-validation.ps1").read_text("utf-8")
        for token in (
            "'SourceContracts'", "'MemoryHTTP'", "'Console'", "'Upgrade'", "'Fresh'",
            "'Runtime'", "'DurableHTTP'", "'Restart'", "'Browser'", "'All'",
            "acc01_org_upgrade.py", "acc01_org_probe.py", "acc01_runtime_fingerprint.py",
            "api-openapi-jsonschema-validation", "source-validation.json",
            "PENDING_OWNER_BROWSER_ACCEPTANCE", "Explicit OwnerRun is required",
            "acc01_004", "--junitxml", "Get-PytestDiagnostics",
            "Get-SafeDiagnosticExcerpt", "failedSubstage", "failedDiagnostics",
            "failedTests", "fullPath", "Get-VitestDiagnostics",
            "console-test.json", "-TestJsonReport",
            "jsonSha256", "failedTestFiles", "passedTestFiles",
        ):
            self.assertIn(token, script)
        # Wrapper contract: declare the parameter, forward it to Vitest with
        # structured JSON output, and preserve the native exit code.
        node_wrapper = (ROOT / "scripts/fp003-node.ps1").read_text("utf-8")
        for token in (
            "[string]$TestJsonReport",
            "elseif ($Task -eq 'test' -and -not [string]::IsNullOrWhiteSpace($TestJsonReport))",
            '& $node $npm run test -- --reporter=default --reporter=json "--outputFile.json=$TestJsonReport"',
            "--outputFile.json=",
            "--reporter=json",
            "$result = $LASTEXITCODE",
            "exit $result",
        ):
            self.assertIn(token, node_wrapper)
        # Caller contract: invoke the wrapper's parameter and pass the evidence path.
        self.assertIn(
            "'-NoProfile','-File',$nodeWrapper,'-Task','test','-TestJsonReport',$vitestJson",
            script,
        )
        self.assertIn("$script:failedExitCode = $nativeExit", script)
        self.assertIn("throw ('Owner command failed: ' + $Name)", script)
        self.assertNotIn("down -v", script)
        self.assertNotIn("Remove-Item -Recurse", script)
        self.assertNotIn("--password", script)
