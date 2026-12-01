#!/usr/bin/env python3
"""Evaluate OpenTofu JSON plans (`tofu show -json`) against zero-destroy and blast-radius safety guardrails.

Enforces the exact policy invariants defined in `policies/terraform_plan_guardrails.rego`
(and additionally invokes `conftest` when installed on PATH):
  - [PLAN-SAFE-001] Zero-destroy / zero-replace on repositories, teams, memberships,
                    and organization/enterprise baseline singletons.
  - [PLAN-SAFE-002] Control-plane self-lockout prevention (`platform-github` & Actions).
  - [PLAN-SAFE-003] Post-plan Tier 1 security floor verification.
  - [PLAN-SAFE-004] Single-apply blast-radius mutation ceiling (default: 25).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REGO_POLICY_PATH = REPO_ROOT / "policies" / "terraform_plan_guardrails.rego"

PROTECTED_NO_DELETE_TYPES = frozenset(
    {
        "github_repository",
        "github_team",
        "github_team_membership",
        "github_membership",
        "github_organization_settings",
        "github_actions_organization_permissions",
        "github_actions_organization_workflow_permissions",
        "github_enterprise_actions_permissions",
        "github_enterprise_actions_workflow_permissions",
        "github_enterprise_security_analysis_settings",
    }
)

MUTATING_ACTIONS = frozenset({"create", "update", "delete"})


def evaluate_plan(
    plan_data: dict,
    *,
    max_changes: int = 25,
    break_glass_override: bool = False,
    mode: str = "apply",
) -> tuple[list[str], list[str], dict[str, int]]:
    """Evaluate a decoded `tofu show -json` plan object.

    Args:
        plan_data: Parsed JSON object from `tofu show -json`.
        max_changes: Maximum mutating resources allowed before triggering blast-radius check.
        break_glass_override: Relax only [PLAN-SAFE-004] for approved bulk waves.
        mode: 'apply' (hard-fail on [PLAN-SAFE-004]) or 'plan' (warn on blast radius while
              still hard-failing on [PLAN-SAFE-001..003] deletes, lockouts, and Tier 1 violations).

    Returns:
        Tuple of (errors, warnings, counts_summary).
    """
    errors: list[str] = []
    warnings: list[str] = []

    resource_changes = plan_data.get("resource_changes")
    if resource_changes is None:
        resource_changes = []
    if not isinstance(resource_changes, list):
        return (["[PLAN-SCHEMA] Expected 'resource_changes' to be a JSON list."], [], {})

    counts = {
        "create": 0,
        "update": 0,
        "delete": 0,
        "replace": 0,
        "import": 0,
        "forget": 0,
        "no_op": 0,
        "mutating_total": 0,
    }
    mutating_addresses: set[str] = set()

    for rc in resource_changes:
        if not isinstance(rc, dict):
            continue
        address = str(rc.get("address", "<unknown>"))
        rtype = str(rc.get("type", "<unknown>"))
        change = rc.get("change") or {}
        if not isinstance(change, dict):
            continue

        actions = change.get("actions") or []
        if not isinstance(actions, list):
            actions = []
        after = change.get("after") if isinstance(change.get("after"), dict) else {}

        if change.get("importing") is not None:
            counts["import"] += 1

        if actions == ["no-op"] or actions == ["read"]:
            counts["no_op"] += 1
        elif actions == ["forget"]:
            counts["forget"] += 1
        elif "delete" in actions and "create" in actions:
            counts["replace"] += 1
        elif actions == ["create"]:
            counts["create"] += 1
        elif actions == ["update"]:
            counts["update"] += 1
        elif actions == ["delete"]:
            counts["delete"] += 1

        if any(a in MUTATING_ACTIONS for a in actions):
            mutating_addresses.add(address)

        # [PLAN-SAFE-001] Hard Zero-Destroy & Zero-Replace on Protected Resources
        if rtype in PROTECTED_NO_DELETE_TYPES and "delete" in actions:
            errors.append(
                f"[PLAN-SAFE-001] Destructive action ({actions}) is blocked on protected resource "
                f"'{address}' ({rtype}). Use archived: true or an explicit "
                "removed { lifecycle { destroy = false } } state detachment instead."
            )
        elif rtype not in PROTECTED_NO_DELETE_TYPES and "delete" in actions:
            warnings.append(
                f"[PLAN-WARN-001] Plan deletes or replaces sub-resource '{address}' ({rtype}) "
                f"with actions {actions}; verify this removal is intentional before approving apply."
            )

        # [PLAN-SAFE-002] Control-Plane Self-Lockout Prevention
        if rtype == "github_actions_organization_permissions" and after.get("enabled_repositories") == "none":
            errors.append(
                f"[PLAN-SAFE-002] Resource '{address}' sets enabled_repositories='none', which would "
                "lock out GitHub Actions CI/CD pipelines across the organization."
            )
        if (
            rtype == "github_repository"
            and after.get("name") == "platform-github"
            and after.get("archived") is True
        ):
            errors.append(
                f"[PLAN-SAFE-002] Control-plane repository '{address}' ('platform-github') "
                "cannot be archived via IaC apply."
            )

        # [PLAN-SAFE-003] Post-Plan Tier 1 Security Floor Verification
        if rtype == "github_repository":
            if after.get("visibility") == "public":
                errors.append(
                    f"[PLAN-SAFE-003] Resource '{address}' attempts to set visibility='public', "
                    "violating the Tier 1 no-public-repos baseline."
                )
            if after.get("archive_on_destroy") is False:
                errors.append(
                    f"[PLAN-SAFE-003] Resource '{address}' attempts to set archive_on_destroy=false, "
                    "violating the Tier 1 repository safety baseline."
                )
        elif rtype == "github_team_repository":
            if after.get("permission") == "admin":
                errors.append(
                    f"[PLAN-SAFE-003] Resource '{address}' attempts to grant permission='admin', "
                    "violating the Tier 1 least-privilege team baseline."
                )
        elif rtype == "github_organization_settings":
            if after.get("members_can_create_public_repositories") is True:
                errors.append(
                    f"[PLAN-SAFE-003] Resource '{address}' attempts to set "
                    "members_can_create_public_repositories=true."
                )
            if after.get("members_can_create_public_pages") is True:
                errors.append(
                    f"[PLAN-SAFE-003] Resource '{address}' attempts to set "
                    "members_can_create_public_pages=true."
                )

    counts["mutating_total"] = len(mutating_addresses)

    # [PLAN-SAFE-004] Single-Apply Blast-Radius Mutation Ceiling
    if not break_glass_override and counts["mutating_total"] > max_changes:
        if mode == "plan":
            warnings.append(
                f"[PLAN-WARN-002] Plan mutates {counts['mutating_total']} resources, exceeding the "
                f"single-apply blast-radius ceiling ({max_changes}). Read-only plan check permitted; "
                "apply via cd-apply.yml in targeted waves (-target=...) or with break-glass approval."
            )
        else:
            errors.append(
                f"[PLAN-SAFE-004] Plan mutates {counts['mutating_total']} resources, exceeding the "
                f"single-apply blast-radius ceiling ({max_changes}). Apply in smaller targeted batches "
                "or approve an explicit break-glass bulk wave."
            )

    return errors, warnings, counts


def render_markdown_summary(
    plan_label: str,
    errors: list[str],
    warnings: list[str],
    counts: dict[str, int],
    *,
    max_changes: int,
    break_glass_override: bool,
    mode: str = "apply",
) -> str:
    """Render a GitHub Step Summary markdown report for reviewers."""
    status = "PASSED" if not errors else "BLOCKED"
    lines = [
        f"### OpenTofu Plan Safety Firewall (`{plan_label}`, mode=`{mode}`): **{status}**",
        "",
        "| Metric | Count |",
        "| :--- | ---: |",
        f"| Create (`+`) | `{counts.get('create', 0)}` |",
        f"| Update (`~`) | `{counts.get('update', 0)}` |",
        f"| Delete (`-`) | `{counts.get('delete', 0)}` |",
        f"| Replace (`-/+`) | `{counts.get('replace', 0)}` |",
        f"| Import | `{counts.get('import', 0)}` |",
        f"| State Detach (`removed`) | `{counts.get('forget', 0)}` |",
        f"| **Total Mutating Resources** | **`{counts.get('mutating_total', 0)}`** (apply ceiling: `{max_changes}`, break-glass: `{break_glass_override}`) |",
        "",
    ]
    if errors:
        lines.append("#### Blocking Safety Violations")
        lines.extend(f"- {err}" for err in errors)
        lines.append("")
    if warnings:
        lines.append("#### Safety & Blast-Radius Warnings")
        lines.extend(f"- {warn}" for warn in warnings)
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate an OpenTofu JSON plan (`tofu show -json`) against zero-destroy safety guardrails."
    )
    parser.add_argument("plan_json", help="Path to the JSON plan output from `tofu show -json`.")
    parser.add_argument(
        "--mode",
        choices=("plan", "apply"),
        default="apply",
        help="Execution mode: 'apply' blocks on [PLAN-SAFE-004] blast-radius ceiling; 'plan' warns on blast radius while still blocking [PLAN-SAFE-001..003].",
    )
    parser.add_argument(
        "--max-changes",
        type=int,
        default=25,
        help="Maximum mutating resources allowed in a single apply without break-glass override (default: 25).",
    )
    parser.add_argument(
        "--allow-break-glass-override",
        action="store_true",
        help="Bypass only the [PLAN-SAFE-004] mutation count ceiling for approved bulk waves (never bypasses zero-destroy or Tier 1 rules).",
    )
    parser.add_argument(
        "--summary-markdown",
        help="Optional file path to append a Markdown safety report (e.g., $GITHUB_STEP_SUMMARY).",
    )
    args = parser.parse_args(argv)

    plan_path = Path(args.plan_json)
    if not plan_path.is_file():
        print(f"ERROR: Plan JSON file not found: {plan_path}", file=sys.stderr)
        return 1

    try:
        plan_data = json.loads(plan_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {plan_path}: {exc}", file=sys.stderr)
        return 1

    if not isinstance(plan_data, dict):
        print(f"ERROR: Expected top-level JSON object in {plan_path}", file=sys.stderr)
        return 1

    errors, warnings, counts = evaluate_plan(
        plan_data,
        max_changes=args.max_changes,
        break_glass_override=args.allow_break_glass_override,
        mode=args.mode,
    )

    # Also invoke Conftest against policies/terraform_plan_guardrails.rego in strict apply mode
    conftest_bin = shutil.which("conftest")
    if (
        conftest_bin
        and REGO_POLICY_PATH.is_file()
        and args.mode == "apply"
        and args.max_changes == 25
        and not args.allow_break_glass_override
    ):
        proc = subprocess.run(
            [conftest_bin, "test", str(plan_path), "-p", str(REGO_POLICY_PATH)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 and not errors:
            errors.append(f"[CONFTEST] Rego evaluation failed:\n{proc.stdout.strip()}\n{proc.stderr.strip()}")

    if args.summary_markdown:
        summary_md = render_markdown_summary(
            plan_path.name,
            errors,
            warnings,
            counts,
            max_changes=args.max_changes,
            break_glass_override=args.allow_break_glass_override,
            mode=args.mode,
        )
        with open(args.summary_markdown, "a", encoding="utf-8") as handle:
            handle.write(summary_md + "\n")

    for warn in warnings:
        print(f"  WARN: {warn}")

    if errors:
        for err in errors:
            print(f"  FAIL: {err}", file=sys.stderr)
        return 1

    print(
        f"  PASS: Plan safety firewall verified '{plan_path.name}' "
        f"(create={counts['create']}, update={counts['update']}, delete={counts['delete']}, "
        f"replace={counts['replace']}, import={counts['import']}, forget={counts['forget']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
