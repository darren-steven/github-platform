# GitHub Actions Workflows (`.github/workflows/`)

This directory contains the CI validation, OpenTofu planning, gated rollout, and manual inventory export workflows for `GHEC-IaC`. All third-party Actions are pinned to full 40-character commit SHAs (enforced by `scripts/validate_agent_guardrails.py`).

## Workflows

| Workflow | Trigger | Purpose & Current Safety State |
| :--- | :--- | :--- |
| [`ci-validate-plan.yml`](./ci-validate-plan.yml) | `pull_request` (`main`), `push` (`main`, `feature/*`, `hotfix/*`) | Always runs `./scripts/validate.sh`. On non-fork PRs/pushes when `vars.TOFU_PLAN_ENABLED == 'true'`, runs `reconcile_rest_dials.py --org taswater --check`, executes read-only `tofu plan` for [`environments/taswater/`](../../environments/taswater/README.md) and [`environments/enterprise/`](../../environments/enterprise/README.md), and validates plans via `validate_tfplan.py --mode plan --summary-markdown "$GITHUB_STEP_SUMMARY"`. |
| [`cd-apply.yml`](./cd-apply.yml) | Manual (`workflow_dispatch` on `main`, serialized per stack via `concurrency`) | Two-stage gated rollout across 4 jobs (`plan-and-verify` → `apply-taswater`, `apply-enterprise`, or `apply-rest-dials`), gated by `vars.TOFU_APPLY_ENABLED == 'true'` and `@taswater/platform-admins` approval in `apply-taswater` / `apply-enterprise`. **Safety Lock Note**: Currently `#tofu apply` is commented out in `apply-taswater` & `apply-enterprise`, and `apply-rest-dials` runs `echo python3 scripts/reconcile_rest_dials.py --org taswater --apply` (which is also `[DRY-RUN]` internally) until Phase 2 cutover. |
| [`export-inventory.yml`](./export-inventory.yml) | Manual (`workflow_dispatch`: `org`, `update_imports`, `update_candidates`, `commit_to_branch`) | Exports `inventory/<org>.inventory.json`, optionally refreshes `environments/<org>/imports.tf` (default `true`) and `candidates/<org>/` (default `false`), always uploads the `github-inventory-<org>` artifact (`14`d retention), and optionally commits refreshed files (`contents: write` scoped strictly to `commit-inventory`). |

## Required Repository Secrets & Variables

- **`secrets.GH_APP_ID`** & **`secrets.GH_APP_PRIVATE_KEY`** *(Read-Only Plan App)*: Used via `actions/create-github-app-token` (SHA-pinned `v2.0.6`) to mint short-lived read-only installation tokens for `ci-validate-plan.yml` and `export-inventory.yml`.
  - Required read scopes: Enterprise Administration/Actions (`enterprise` plan), Organization `Members: Read`, `Administration: Read`, Billing/Copilot/Codespaces (`reconcile_rest_dials.py --check`), and Repository `Metadata: Read`, `Administration: Read`, `Contents: Read` (`CODEOWNERS`), `Code scanning alerts: Read`, and `Environments: Read`.
- **`secrets.GH_APPLY_APP_ID`** & **`secrets.GH_APPLY_APP_PRIVATE_KEY`** *(Environment-Scoped Apply App)*: Stored inside the protected `apply-taswater` and `apply-enterprise` GitHub Environments (never exposed to PRs). Scoped to required Organization/Repository write permissions (plus Enterprise Administration/Actions write for `apply-enterprise`), without Enterprise/Org Owner membership or SAML mutation rights.
- **`vars.TOFU_PLAN_ENABLED`**: Set to `'true'` in repository variables to enable the live OpenTofu plan jobs in `ci-validate-plan.yml`.
- **`vars.TOFU_APPLY_ENABLED`**: Set to `'true'` once Azure Blob OIDC remote state (`azurerm`) and dry-run safety lock removal are ready for Phase 2 wave execution in `cd-apply.yml`.

## Targeted Canary & Wave Rollout (`cd-apply.yml`)

To stay within the `25`-resource blast-radius ceiling (`[PLAN-SAFE-004]`) and avoid GitHub secondary API rate limits during initial Day-0 onboarding (`795` HCL resources in `taswater`), trigger `cd-apply.yml` in targeted waves using its `workflow_dispatch` inputs:

- **`stack`**: `taswater`, `enterprise`, or `taswater-rest-dials`.
- **`target`** *(optional)*: Narrow OpenTofu `-target` address — e.g., `module.teams` (Wave 1), `module.repositories.github_repository.this["platform-github"]` → `module.repositories.github_repository.this` → `module.org_baseline` (Wave 2), `github_repository_dependabot_security_updates.this` → `github_team_repository.this` (Wave 3), or `github_repository_ruleset.default_branch` (Wave 4).
- **`max_changes`**: Per-run mutation ceiling (default `25`; raise to `200`–`300` for approved resource-type waves).
- **`break_glass_bulk_wave`**: Bypasses only the `[PLAN-SAFE-004]` count ceiling for peer-reviewed bulk waves (never bypasses `[PLAN-SAFE-001..003]`).

See the full step-by-step runbook in [`docs/apply-rollout-guide.md`](../../docs/apply-rollout-guide.md).

## Cross-Platform Case-Sensitivity Safeguards

All workflow inputs (`org`) are automatically normalized to **lowercase** (`taswater`, never `TasWater`) before writing to `inventory/`, `candidates/`, `config/orgs/`, or `environments/`, and verified by `./scripts/validate.sh` so checkouts work identically on Windows, macOS, and Linux.
