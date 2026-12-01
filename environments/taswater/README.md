# Environment Stack: `taswater` (Phase 1 — Plan-Only Alignment)

This root OpenTofu stack compiles [`config/orgs/taswater/`](../../config/orgs/taswater/README.md) and [`config/enterprise.yaml`](../../config/enterprise.yaml) into an execution plan against the **`taswater`** GitHub Organization.

## Stack Files

| File | Purpose |
| :--- | :--- |
| [`versions.tf`](./versions.tf) | Pins OpenTofu `>= 1.8.0` and `integrations/github` `~> 6.6`. |
| [`backend.tf`](./backend.tf) | Configures local state for Phase 1 development, with a commented Azure Storage remote-state blueprint for Phase 2. |
| [`providers.tf`](./providers.tf) | Configures the `github` provider scoped to `taswater` (reads `GITHUB_TOKEN` from environment). |
| [`variables.tf`](./variables.tf) | Declares paths to `config/enterprise.yaml` and `config/orgs/taswater`. |
| [`main.tf`](./main.tf) | Wires `config-resolver` → `org-baseline`, `teams`, and `domain-repositories`. |
| [`imports.tf`](./imports.tf) | Config-driven `import {}` blocks generated from `inventory/taswater.inventory.json` so `tofu plan` diffs existing GitHub resources in-place. |
| [`outputs.tf`](./outputs.tf) | Prints concise counts of resolved teams, domains, repositories, rulesets, and environments. |

## How to Run a Safe Local Plan (Read-Only)

1. **Authenticate** in your terminal (token stays in memory only — never written to disk):
   ```bash
   gh auth login
   export GITHUB_TOKEN="$(gh auth token)"
   ```
2. **Run the unified plan wrapper** from the repository root:
   ```bash
   ./scripts/tofu-plan.sh taswater
   ```
   This script automatically:
   - Runs `./scripts/validate.sh` (JSON Schema, cross-file integrity, OPA policy, and HCL guardrails).
   - Runs `tofu init` inside `environments/taswater/`.
   - Runs `tofu plan` (read-only) and displays exact in-place diffs (`~`) against live GitHub.
3. **Refresh `imports.tf`** if you rename or reorganize teams/repositories during alignment:
   ```bash
   python3 scripts/generate_imports.py --org taswater
   ```

## Phase 2: Gated Apply & Targeted Wave Rollout

Once `backend.tf` is switched from `local` to `azurerm` OIDC remote state and `vars.TOFU_APPLY_ENABLED == 'true'`, production changes are applied exclusively via [`.github/workflows/cd-apply.yml`](../../.github/workflows/cd-apply.yml) behind the **`apply-taswater`** GitHub Environment (`@taswater/platform-admins` approval, `prevent_self_review = true`).

Because [`scripts/validate_tfplan.py`](../../scripts/validate_tfplan.py) enforces a zero-destroy firewall (`[PLAN-SAFE-001]`) and a `25`-resource single-apply ceiling (`[PLAN-SAFE-004]`), roll out initial Day-0 alignment in **targeted waves** (`target` input on `cd-apply.yml`):

1. **Wave 1 (`module.teams`)**: Import and align all 16 teams (`<= 25` changes).
2. **Wave 2 (`module.repositories.github_repository.this["platform-github"]`, then `module.org_baseline`)**: Canary `platform-github` and lock in organization settings (`17115435`) + Actions allowlists.
3. **Wave 3 (`module.repositories.github_repository.this` → `github_repository_dependabot_security_updates.this` → `github_team_repository.this`)**: Import and align repositories and team permissions (`max_changes: 200`–`300`).
4. **Wave 4 (`module.repositories.github_repository_ruleset.default_branch`, then full stack)**: Roll out branch/tag Repository Rulesets and verify zero remaining drift.

Full runbook, prerequisites, and safe `archived: true` / `removed {}` retirement procedures: **[Gated Apply & Wave Rollout Guide](../../docs/apply-rollout-guide.md)**.
