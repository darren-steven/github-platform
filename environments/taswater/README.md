# Environment Stack: `taswater` (Phase 1 — Plan-Only Alignment)

This root OpenTofu stack compiles [`config/orgs/taswater/`](../../config/orgs/taswater/README.md) and [`config/enterprise.yaml`](../../config/enterprise.yaml) into an execution plan (**795 HCL resource instances**) against the **`taswater`** GitHub Organization (`id: 17115435`).

## Stack Files

| File | Purpose |
| :--- | :--- |
| [`versions.tf`](./versions.tf) | Pins OpenTofu `>= 1.8.0` and `integrations/github` `~> 6.6` (`6.13.0` locked). |
| [`backend.tf`](./backend.tf) | Configures `backend "local"` for Phase 1 development, with a commented Azure Storage (`azurerm`) OIDC remote-state blueprint for Phase 2. |
| [`providers.tf`](./providers.tf) | Configures the `github` provider scoped to `taswater` (reads `GITHUB_TOKEN` from environment). |
| [`variables.tf`](./variables.tf) | Declares paths to `config/enterprise.yaml` and `config/orgs/taswater`. |
| [`main.tf`](./main.tf) | Wires `config-resolver` → `org-baseline`, `teams`, and `domain-repositories`. |
| [`imports.tf`](./imports.tf) | **408** config-driven `import {}` blocks generated from the intersection of `inventory/taswater.inventory.json` and `config/orgs/taswater/` (`3` org singletons including ID `17115435`, `15` existing teams, `151` repos, `151` Dependabot security updates, `1` Jira autolink `platform-github/PPLCTNS-`, and `87` existing team-repo links). *(Existing deployment environments such as `AzureNamingTool:Development` are not auto-emitted by `generate_imports.py`.)* |
| [`outputs.tf`](./outputs.tf) | Exports `config_summary` (`organization`, `team_count`, `domain_count`, `repository_count`) and `repository_resource_counts` (`repositories`, `rulesets`, `release_tag_rulesets`, `team_access_links`, `environments`, `actions_variables`, `jira_autolinks`). |

## How to Run a Safe Local Plan (Read-Only)

1. **Authenticate** in your terminal (token stays in memory only — never written to disk):
   ```bash
   gh auth login
   export GITHUB_TOKEN="$(gh auth token)"
   ```
2. **Run the unified plan wrapper** from the repository root (extra `tofu plan` flags such as `-target=...` are forwarded):
   ```bash
   ./scripts/tofu-plan.sh taswater
   ```
   This script automatically:
   - Runs `./scripts/validate.sh` (JSON Schema, cross-file integrity, OPA/Python policy, regression tests, HCL guardrails, and skill/SHA/path checks).
   - Runs `tofu init` inside `environments/taswater/`.
   - Runs `tofu plan` (read-only) and displays exact in-place diffs (`~`) against live GitHub.
3. **Refresh `imports.tf`** if you rename or reorganize teams/repositories or refresh `inventory/taswater.inventory.json`:
   ```bash
   python3 scripts/generate_imports.py --org taswater
   ```

## Phase 2: Gated Apply & Targeted Wave Rollout

Once `backend.tf` is switched from `local` to `azurerm` OIDC remote state, `vars.TOFU_APPLY_ENABLED == 'true'`, and the Phase 2 dry-run safety locks (`#tofu apply` and `echo` / `[DRY-RUN]` in `cd-apply.yml` & `scripts/reconcile_rest_dials.py`) are uncommented, production changes are applied exclusively via [`.github/workflows/cd-apply.yml`](../../.github/workflows/cd-apply.yml) behind the **`apply-taswater`** GitHub Environment (`@taswater/platform-admins` approval, `prevent_self_review = true`).

Because [`scripts/validate_tfplan.py`](../../scripts/validate_tfplan.py) enforces a zero-destroy firewall (`[PLAN-SAFE-001]`) and a `25`-resource single-apply ceiling (`[PLAN-SAFE-004]`), roll out initial Day-0 alignment in **targeted waves** (`target` input on `cd-apply.yml`):

1. **Wave 1 (`module.teams`)**: Import 15 existing teams and create `platform-admins` (`16` total, `<= 25` changes).
2. **Wave 2 (`github_repository.this["platform-github"]` → `github_repository.this` → `module.org_baseline`)**: Canary `platform-github`, import all 151 repositories (`max_changes: 200`, populating `repository_ids_by_name`), then lock in `module.org_baseline` (`17115435` + Actions allowlists, `<= 25` changes).
3. **Wave 3 (`github_repository_dependabot_security_updates.this` → `github_team_repository.this`)**: Import/align Dependabot security updates (`151`) and team permissions (`169`, `max_changes: 200`–`300`).
4. **Wave 4 (`github_repository_ruleset.default_branch`, then full stack)**: Roll out `151` default-branch rulesets and `149` release-tag rulesets (`max_changes: 200`), Jira autolinks, and environments, verifying zero remaining drift.

Full runbook, prerequisites, and safe `archived: true` / `removed {}` retirement procedures: **[Gated Apply & Wave Rollout Guide](../../docs/apply-rollout-guide.md)**.
