# Environment Stack: `enterprise` (Enterprise-Wide Baseline)

This root OpenTofu stack manages **GitHub Enterprise Cloud** settings defined in [`config/enterprise.yaml`](../../config/enterprise.yaml) that require Enterprise-scoped authentication, keeping them isolated from per-organization stacks (`environments/<org>/`).

## Stack Files

| File | Purpose |
| :--- | :--- |
| [`versions.tf`](./versions.tf) | Pins OpenTofu `>= 1.8.0` and `integrations/github` `~> 6.6` (`6.13.0` locked). |
| [`backend.tf`](./backend.tf) | Configures `backend "local"` for Phase 1, with a commented `azurerm` OIDC remote-state blueprint for Phase 2. |
| [`providers.tf`](./providers.tf) | Configures the `github` provider with `owner` resolved from `enterprise.slug` in `config/enterprise.yaml`. |
| [`variables.tf`](./variables.tf) | Declares `enterprise_config_path` (default `"../../config/enterprise.yaml"`). |
| [`main.tf`](./main.tf) | Invokes [`modules/enterprise-baseline`](../../modules/enterprise-baseline/README.md). |
| [`outputs.tf`](./outputs.tf) | Exports `enterprise_slug` and `enterprise_defaults_summary`. |

> **Import Note**: Unlike organization stacks, `environments/enterprise/` does not use `scripts/generate_imports.py`. If singleton enterprise resources (`github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, `github_enterprise_security_analysis_settings`) already exist in GHEC prior to first apply, add `import {}` blocks for the enterprise slug/ID before Wave 5.

## How to Run a Safe Local Plan (Read-Only)

```bash
gh auth login
export GITHUB_TOKEN="$(gh auth token)"
./scripts/tofu-plan.sh enterprise
```

> **Note**: Phase 1 uses local state (`backend "local"`) and manages `data.github_enterprise`, `data.github_organization`, `github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, `github_enterprise_security_analysis_settings`, and `github_enterprise_actions_runner_group`. In [`cd-apply.yml`](../../.github/workflows/cd-apply.yml) (`stack: enterprise`, `apply-enterprise` approval gate), `#tofu apply` remains commented out until Phase 2 cutover — see [`docs/apply-rollout-guide.md`](../../docs/apply-rollout-guide.md).
