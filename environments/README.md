# OpenTofu Environments (`environments/`)

Each subdirectory under `environments/` is an independent **root OpenTofu stack**—either the dedicated enterprise stack (`environments/enterprise/`, corresponding to `config/enterprise.yaml`) or a per-organization stack (`environments/<org>/`, corresponding 1:1 to `config/orgs/<org>/`).

## Why Separate Root Stacks?

The `integrations/github` provider scopes settings, teams, and repositories to a single `owner` slug. Separating the enterprise baseline and each organization into independent root stacks:
- **Isolates blast radius, credentials, and state files** between enterprise-scoped policies and organization-scoped resources.
- **Mirrors `config/enterprise.yaml` and `config/orgs/<org>/`** 1:1 so contributors can immediately locate any stack.
- **Avoids multi-provider alias complexity** inside reusable modules.

## Active Stacks

| Stack | Config Source | State Mode | Status |
| :--- | :--- | :--- | :--- |
| [`enterprise/`](./enterprise/README.md) | [`config/enterprise.yaml`](../config/enterprise.yaml) | Local state (Phase 1 — Enterprise Baseline) | Active |
| [`taswater/`](./taswater/README.md) | [`config/orgs/taswater/`](../config/orgs/taswater/README.md) | Local state (Phase 1 — Plan-Only Alignment; `795` resources / `408` imports) | Active |

## Lifecycle Phases

1. **Phase 1 — Local-State Plan-Only Alignment (Current)**:
   - Uses local state (`backend "local"`) and config-driven `import {}` blocks (`environments/<org>/imports.tf`) to diff YAML configuration against live GitHub without modifying any resources.
   - Run safely via `./scripts/tofu-plan.sh taswater` or `./scripts/tofu-plan.sh enterprise`.
2. **Phase 2 — Production Remote State & Gated Wave Apply**:
   - Switches `backend.tf` to encrypted Azure Storage remote state (`azurerm`) with Entra ID / OIDC state locking, Blob Versioning, and Soft Delete.
   - Executes read-only `tofu plan` + safety firewall (`validate_tfplan.py --mode plan`) on Pull Requests via [`ci-validate-plan.yml`](../.github/workflows/ci-validate-plan.yml) and two-stage saved-plan `tofu apply` + REST reconciliation (`taswater-rest-dials`) via [`cd-apply.yml`](../.github/workflows/cd-apply.yml) behind protected GitHub Environments (`apply-taswater`, `apply-enterprise`) *(currently safety-locked with mutating commands commented/echo-prefixed until cutover)*.
   - Initial org onboarding is rolled out in narrow `-target` waves (`module.teams` → `github_repository` → `module.org_baseline` → `github_repository_dependabot_security_updates` / `github_team_repository` → `github_repository_ruleset`) — see the [Gated Apply & Wave Rollout Guide](../docs/apply-rollout-guide.md).
