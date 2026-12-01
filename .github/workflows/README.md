# GitHub Actions Workflows (`.github/workflows/`)

This directory contains the CI validation, OpenTofu planning, and manual inventory export workflows for `GHEC-IaC`.

## Workflows

| Workflow | Trigger | Purpose |
| :--- | :--- | :--- |
| [`ci-validate-plan.yml`](./ci-validate-plan.yml) | `pull_request` (`main`), `push` (`main`, `feature/*`, `hotfix/*`) | Runs `./scripts/validate.sh` on every change, executes read-only `tofu plan` runs for [`environments/taswater/`](../../environments/taswater/README.md) and [`environments/enterprise/`](../../environments/enterprise/README.md) when `vars.TOFU_PLAN_ENABLED == 'true'`, and checks plans against [`scripts/validate_tfplan.py`](../../scripts/validate_tfplan.py). |
| [`cd-apply.yml`](./cd-apply.yml) | Manual (`workflow_dispatch` on `main`) | Two-stage gated apply workflow: builds a saved `tfplan`, enforces the zero-destroy/blast-radius firewall (`validate_tfplan.py`) + remote-state check, verifies `sha256sum`, and applies only after `platform-admins` approval in the `apply-taswater` or `apply-enterprise` GitHub Environment when `vars.TOFU_APPLY_ENABLED == 'true'`. |
| [`export-inventory.yml`](./export-inventory.yml) | Manual (`workflow_dispatch`) | Exports a fresh point-in-time snapshot (`inventory/<org>.inventory.json`), regenerates `environments/<org>/imports.tf` (and optionally `candidates/<org>/`), uploads an Actions artifact, and optionally commits the refreshed files back to the branch. |

## Required Repository Secrets & Variables

- **`secrets.GH_APP_ID`** & **`secrets.GH_APP_PRIVATE_KEY`** *(Read-Only Plan App)*: GitHub App credentials used via `actions/create-github-app-token@v2` to mint short-lived read-only installation tokens in memory for PR planning and inventory export.
  - Required read permissions for `export-inventory.yml` and `tofu plan`: Organization `Members: Read`, Organization `Administration: Read`, Repository `Metadata: Read`, Repository `Administration: Read` (needed for branch protections and autolinks), and Repository `Environments: Read`.
- **`secrets.GH_APPLY_APP_ID`** & **`secrets.GH_APPLY_APP_PRIVATE_KEY`** *(Environment-Scoped Apply App)*: Stored inside the protected `apply-taswater` and `apply-enterprise` GitHub Environments (never exposed to PRs). Scoped to least-privilege write permissions without Enterprise Owner or SAML mutation rights.
- **`vars.TOFU_PLAN_ENABLED`**: Set to `'true'` in repository variables to enable the live OpenTofu plan jobs in `ci-validate-plan.yml`.
- **`vars.TOFU_APPLY_ENABLED`**: Set to `'true'` only after remote state (`azurerm` OIDC backend) and zero-destroy import alignment are complete to unlock stage-2 apply jobs in `cd-apply.yml`.

## Targeted Canary & Wave Rollout (`cd-apply.yml`)

To avoid exceeding the default `25`-resource blast-radius ceiling (`[PLAN-SAFE-004]`) or hitting GitHub secondary API rate limits during initial Day-0 onboarding (~700+ resources), trigger `cd-apply.yml` in targeted waves using its `workflow_dispatch` inputs:

- **`stack`**: `taswater`, `enterprise`, or `taswater-rest-dials`.
- **`target`** *(optional)*: Narrow OpenTofu `-target` address for staged rollouts — e.g., `module.teams` (Wave 1), `module.org_baseline` (Wave 2), `module.repositories.github_repository.this` (Wave 3), or a single canary repo `module.repositories.github_repository.this["platform-github"]`.
- **`max_changes`**: Per-run mutation ceiling (default `25`; raise to `200`–`300` for approved resource-type waves).
- **`break_glass_bulk_wave`**: Bypasses only the `[PLAN-SAFE-004]` count ceiling for peer-reviewed bulk waves (never bypasses `[PLAN-SAFE-001..003]` zero-destroy, self-lockout, or Tier 1 security rules).

See the full step-by-step runbook in [`docs/apply-rollout-guide.md`](../../docs/apply-rollout-guide.md).

## Cross-Platform Case-Sensitivity Safeguards

All workflow inputs (`org`) are automatically normalized to **lowercase** (`taswater`, never `TasWater`) before writing to `inventory/`, `candidates/`, `config/orgs/`, or `environments/`, and verified by `./scripts/validate.sh` so checkouts work identically on Windows, macOS, and Linux.
