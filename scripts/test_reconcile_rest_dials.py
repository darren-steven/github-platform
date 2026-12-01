#!/usr/bin/env python3
"""Offline unit tests for scripts/reconcile_rest_dials.py."""

from datetime import datetime, timezone
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import reconcile_rest_dials as rec  # noqa: E402


class MockRestClient:
    """In-memory mock of GitHub REST endpoints for deterministic reconciler tests."""

    def __init__(self):
        self.mutations = []
        self.org_state = {
            "login": "taswater",
            "members_can_change_repo_visibility": True,
            "members_can_delete_repositories": True,
            "members_can_delete_issues": False,
            "members_can_invite_outside_collaborators": True,
            "deploy_keys_enabled_for_repositories": False,
            "secret_scanning_validity_checks_enabled": True,
        }
        self.org_retention = {"days": 90}
        self.budgets = {"budgets": []}
        self.copilot_seats = [
            {
                "assignee": {"login": "dormant-dev"},
                "last_activity_at": "2026-09-01T00:00:00Z",
                "assigning_team": None,
            },
            {
                "assignee": {"login": "active-dev"},
                "last_activity_at": "2026-11-28T00:00:00Z",
                "assigning_team": {"slug": "bsa"},
            },
        ]
        self.outside_collabs = [{"login": "vendor-guest"}]

    def request_json(self, method, path, payload=None, params=None, allow_optional=False):
        if method != "GET":
            self.mutations.append((method, path, payload))
        if path == "/orgs/taswater" and method == "GET":
            return dict(self.org_state)
        if path == "/orgs/taswater/actions/permissions/artifact-and-log-retention" and method == "GET":
            return dict(self.org_retention)
        if path == "/organizations/taswater/settings/billing/budgets" and method == "GET":
            return dict(self.budgets)
        if path == "/repos/taswater/svc-active/code-scanning/default-setup" and method == "GET":
            return {"state": "not-configured"}
        if path.startswith("/repos/taswater/svc-active/contents/") and method == "GET":
            return None
        if path == "/orgs/taswater/teams/platform-admins/external-groups" and method == "GET":
            return {"groups": [{"group_id": "different-guid"}]}
        return {}

    def get_paginated(self, path, list_key=None, allow_optional=True):
        if path == "/orgs/taswater/copilot/billing/seats":
            return list(self.copilot_seats)
        if path == "/orgs/taswater/outside_collaborators":
            return list(self.outside_collabs)
        return []


def sample_resolved_config() -> dict:
    return {
        "enterprise": {},
        "org": {
            "organization": {"slug": "taswater"},
            "security_dials": {
                "members_can_invite_outside_collaborators": False,
                "deploy_keys_enabled_for_repositories": False,
                "secret_scanning_validity_checks_enabled": True,
            },
            "actions_dials": {
                "artifact_retention_days": 14,
            },
            "copilot_dials": {
                "enabled": True,
                "seat_management": "assign_selected",
                "assigned_teams": ["bsa"],
                "inactive_seat_reclamation_days": 30,
            },
            "codespaces_dials": {
                "enabled": False,
                "access_policy": "disabled",
            },
            "billing_budgets": [
                {
                    "product_sku": "actions",
                    "budget_amount_usd": 500,
                    "prevent_further_usage": True,
                    "alert_recipients": ["finops@taswater.com.au"],
                }
            ],
        },
        "teams": [
            {
                "slug": "platform-admins",
                "idp_group_id": "11111111-1111-1111-1111-111111111111",
            }
        ],
        "repositories": [
            {
                "name": "svc-active",
                "archived": False,
                "default_branch": "main",
                "artifact_retention_days": 14,
                "has_custom_retention": False,
                "code_scanning_default_setup": True,
                "require_code_owner_reviews": True,
            },
            {
                "name": "svc-archived",
                "archived": True,
                "default_branch": "master",
                "artifact_retention_days": 14,
                "has_custom_retention": True,
                "code_scanning_default_setup": True,
                "require_code_owner_reviews": True,
            },
        ],
    }


class ReconcileRestDialsTests(unittest.TestCase):
    def test_check_mode_detects_drifts_streams_progress_and_performs_zero_mutations(self):
        client = MockRestClient()
        fixed_now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        progress_lines = []
        res = rec.reconcile_organization(
            client,
            sample_resolved_config(),
            apply_changes=False,
            now_utc=fixed_now,
            progress_callback=progress_lines.append,
        )

        self.assertEqual(client.mutations, [])
        surfaces = {d["surface"] for d in res["drifts"]}
        self.assertIn("org_settings", surfaces)
        self.assertIn("artifact_retention", surfaces)
        self.assertIn("billing_budgets", surfaces)
        self.assertIn("code_scanning_default_setup", surfaces)

        # Verify incremental stage and per-repository progress lines fired
        joined_progress = "\n".join(progress_lines)
        self.assertIn("[1/7] Checking organization REST security locks", joined_progress)
        self.assertIn("[6/7] Auditing 2 repository(ies)", joined_progress)
        self.assertIn("[repo 1/2] svc-active (main)", joined_progress)
        self.assertIn("[repo 2/2] svc-archived (archived - skipped)", joined_progress)
        self.assertIn("[7/7] Auditing outside collaborators", joined_progress)

        # Archived repositories must never be flagged or mutated
        targets = {d["target"] for d in res["drifts"]}
        self.assertNotIn("repo:svc-archived.code_scanning_default_setup", targets)

        # Metadata-only & FinOps warnings must fire
        joined_warnings = "\n".join(res["warnings"])
        self.assertIn("[FINOPS-COPILOT-IDLE]", joined_warnings)
        self.assertIn("[FINOPS-OUTSIDE-COLLABS]", joined_warnings)
        self.assertIn("[IDP-METADATA-DRIFT]", joined_warnings)
        self.assertIn("[REPO-CODEOWNERS-MISSING]", joined_warnings)

    def test_apply_mode_respects_commented_out_safety_locks(self):
        client = MockRestClient()
        fixed_now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        res = rec.reconcile_organization(
            client, sample_resolved_config(), apply_changes=True, now_utc=fixed_now
        )

        # All mutating REST calls (PUT/POST/PATCH/DELETE) are commented out for Phase 1 safety
        self.assertEqual(client.mutations, [])
        self.assertTrue(len(res["applied"]) >= 5)
        self.assertTrue(all(item.startswith("[DRY-RUN]") for item in res["applied"]))
        self.assertFalse(any("svc-archived" in item for item in res["applied"]))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReconcileRestDialsTests)
    runner = unittest.TextTestRunner(verbosity=1)
    result = runner.run(suite)
    if not result.wasSuccessful():
        sys.exit(1)
    print("  PASS: REST governance reconciler (--check & --apply) unit tests verified.")
