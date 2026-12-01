#!/usr/bin/env python3
"""Unit tests for OpenTofu plan safety firewall (`scripts/validate_tfplan.py`)."""

import unittest

from validate_tfplan import evaluate_plan


def _rc(address: str, rtype: str, actions: list[str], after: dict | None = None, importing: dict | None = None) -> dict:
    change: dict = {"actions": actions, "after": after or {}}
    if importing is not None:
        change["importing"] = importing
    return {"address": address, "type": rtype, "change": change}


class ValidateTfPlanTests(unittest.TestCase):
    def test_safe_create_update_import_and_forget_pass(self):
        plan = {
            "resource_changes": [
                _rc(
                    'module.repositories.github_repository.this["api-orders"]',
                    "github_repository",
                    ["create"],
                    {"name": "api-orders", "visibility": "private", "archive_on_destroy": True},
                ),
                _rc(
                    'module.teams.github_team.root["platform-admins"]',
                    "github_team",
                    ["update"],
                    {"name": "Platform Admins", "privacy": "closed"},
                    importing={"id": "12345"},
                ),
                _rc(
                    'module.repositories.github_repository.this["retired-legacy"]',
                    "github_repository",
                    ["forget"],
                ),
            ]
        }
        errors, warnings, counts = evaluate_plan(plan)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(counts["create"], 1)
        self.assertEqual(counts["update"], 1)
        self.assertEqual(counts["import"], 1)
        self.assertEqual(counts["forget"], 1)
        self.assertEqual(counts["mutating_total"], 2)

    def test_blocks_delete_and_replace_on_protected_types(self):
        for rtype, actions in (
            ("github_repository", ["delete"]),
            ("github_repository", ["delete", "create"]),
            ("github_team", ["delete"]),
            ("github_team_membership", ["delete"]),
            ("github_membership", ["delete"]),
            ("github_organization_settings", ["create", "delete"]),
            ("github_enterprise_actions_permissions", ["delete"]),
        ):
            with self.subTest(rtype=rtype, actions=actions):
                plan = {"resource_changes": [_rc(f"test.{rtype}", rtype, actions)]}
                errors, _, _ = evaluate_plan(plan)
                self.assertTrue(any("[PLAN-SAFE-001]" in e for e in errors), errors)

    def test_warns_but_allows_subresource_deletions(self):
        plan = {
            "resource_changes": [
                _rc(
                    'module.repositories.github_actions_variable.this["repo:OLD_VAR"]',
                    "github_actions_variable",
                    ["delete"],
                )
            ]
        }
        errors, warnings, _ = evaluate_plan(plan)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("[PLAN-WARN-001]", warnings[0])

    def test_blocks_control_plane_self_lockout(self):
        plan_disable_actions = {
            "resource_changes": [
                _rc(
                    "module.org_baseline.github_actions_organization_permissions.this",
                    "github_actions_organization_permissions",
                    ["update"],
                    {"enabled_repositories": "none"},
                )
            ]
        }
        errors, _, _ = evaluate_plan(plan_disable_actions)
        self.assertTrue(any("[PLAN-SAFE-002]" in e for e in errors))

        plan_archive_control_repo = {
            "resource_changes": [
                _rc(
                    'module.repositories.github_repository.this["platform-github"]',
                    "github_repository",
                    ["update"],
                    {"name": "platform-github", "archived": True, "visibility": "private", "archive_on_destroy": True},
                )
            ]
        }
        errors, _, _ = evaluate_plan(plan_archive_control_repo)
        self.assertTrue(any("[PLAN-SAFE-002]" in e for e in errors))

    def test_blocks_tier1_post_plan_violations(self):
        plan = {
            "resource_changes": [
                _rc(
                    'module.repositories.github_repository.this["bad-repo"]',
                    "github_repository",
                    ["create"],
                    {"name": "bad-repo", "visibility": "public", "archive_on_destroy": False},
                ),
                _rc(
                    'module.repositories.github_team_repository.this["bad-repo:bsa"]',
                    "github_team_repository",
                    ["create"],
                    {"permission": "admin"},
                ),
            ]
        }
        errors, _, _ = evaluate_plan(plan)
        self.assertEqual(len([e for e in errors if "[PLAN-SAFE-003]" in e]), 3)

    def test_enforces_blast_radius_ceiling_and_break_glass_override(self):
        changes = [
            _rc(
                f'module.repositories.github_repository.this["svc-{i}"]',
                "github_repository",
                ["update"],
                {"name": f"svc-{i}", "visibility": "private", "archive_on_destroy": True},
            )
            for i in range(6)
        ]
        plan = {"resource_changes": changes}

        errors, _, _ = evaluate_plan(plan, max_changes=5, break_glass_override=False)
        self.assertTrue(any("[PLAN-SAFE-004]" in e for e in errors))

        errors_override, _, _ = evaluate_plan(plan, max_changes=5, break_glass_override=True)
        self.assertEqual(errors_override, [])

        errors_plan_mode, warnings_plan_mode, _ = evaluate_plan(plan, max_changes=5, mode="plan")
        self.assertEqual(errors_plan_mode, [])
        self.assertTrue(any("[PLAN-WARN-002]" in w for w in warnings_plan_mode))

        # Destructive changes must STILL fail even in --mode plan
        destructive_plan = {
            "resource_changes": changes + [_rc('module.repositories.github_repository.this["svc-0"]', "github_repository", ["delete"])]
        }
        errors_destructive_plan, _, _ = evaluate_plan(destructive_plan, max_changes=5, mode="plan")
        self.assertTrue(any("[PLAN-SAFE-001]" in e for e in errors_destructive_plan))


if __name__ == "__main__":
    unittest.main()
