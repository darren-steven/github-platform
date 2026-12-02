# Module: `enterprise-baseline`

Manages **GitHub Enterprise Cloud** enterprise-level resources natively supported by the `integrations/github` provider, sourced from [`config/enterprise.yaml`](../../config/enterprise.yaml).

## Requirements

- **OpenTofu**: `>= 1.8.0`
- **Provider**: `integrations/github` `~> 6.6` (`6.13.0` locked)

## Resources & Data Sources Managed

| Resource | YAML Source | Tier 1 Safeguards |
| :--- | :--- | :--- |
| `data.github_enterprise.this` | `enterprise.yaml` → `enterprise.slug` | Resolves the canonical Enterprise ID for downstream enterprise resources. |
| `data.github_organization.managed` | `enterprise.yaml` → `enterprise.managed_organizations[*]` | Resolves numeric organization IDs for scoping enterprise runner groups. |
| `github_enterprise_actions_permissions.this` | `enterprise.yaml` → `enterprise_defaults.actions.allowed_actions` | Sets `enabled_organizations = "all"`, restricts reusable Actions to `selected` (`github_owned_allowed = true`, `verified_allowed = true`) or `local_only`, and sets `prevent_destroy = true`. |
| `github_enterprise_actions_workflow_permissions.this` | `enterprise.yaml` → `enterprise_defaults.actions` | Hardcodes `default_workflow_permissions = "read"`, `can_approve_pull_request_reviews = false`, and `prevent_destroy = true`. |
| `github_enterprise_security_analysis_settings.this` | `enterprise.yaml` → `security_settings` | Enforces enterprise secret scanning, push protection, partner validity checks, and `prevent_destroy = true`. |
| `github_enterprise_actions_runner_group.this` | `enterprise.yaml` → `enterprise_defaults.actions.runner_groups[*]` | Hardcodes `allows_public_repositories = false`, scopes `selected_organization_ids`, and supports workflow restrictions. |

## Inputs & Outputs

- **Inputs**: `enterprise_config_path` (`string` — path to `config/enterprise.yaml`).
- **Outputs**:
  - `enterprise_slug`: Governed GitHub Enterprise slug.
  - `enterprise_id`: Resolved GitHub Enterprise GraphQL/node ID.
  - `enterprise_defaults_summary`: Summary object surfacing `copilot_policy_mode`, `copilot_public_code_policy`, `codespaces_policy_mode`, `codespaces_max_idle_minutes`, `codespaces_max_retention_days`, `max_org_monthly_budget_usd`, and `enterprise_runner_group_count`.

## Policy Ceilings & Organization REST Reconciler

Enterprise Copilot ceilings (`enterprise_defaults.copilot`), Codespaces ceilings (`enterprise_defaults.codespaces`), Actions retention ceilings (`max_artifact_retention_days`), and budget ceilings (`max_org_monthly_budget_usd`) are enforced at validation time by JSON Schema, OPA Rego, and [`scripts/validate_config.py`](../../scripts/validate_config.py), while per-organization runtime endpoints (`/orgs/{org}/copilot/billing/seats`, `/orgs/{org}/codespaces/access`, `/organizations/{org}/settings/billing/budgets`) are audited by [`scripts/reconcile_rest_dials.py`](../../scripts/reconcile_rest_dials.py).
