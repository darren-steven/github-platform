# Module: `enterprise-baseline`

Manages **GitHub Enterprise Cloud** enterprise-level resources natively supported by the `integrations/github` provider, sourced from [`config/enterprise.yaml`](../../config/enterprise.yaml).

## Resources Managed (Native `integrations/github`)

| Resource | YAML Source | Tier 1 Safeguards |
| :--- | :--- | :--- |
| `data.github_enterprise.this` | `enterprise.yaml` → `enterprise.slug` | Resolves the canonical Enterprise ID for downstream enterprise resources. |
| `github_enterprise_actions_permissions.this` | `enterprise.yaml` → `enterprise_defaults.actions.allowed_actions` | Restricts enterprise reusable Actions to `selected` or `local_only` (`prevent_destroy = true`). |
| `github_enterprise_actions_workflow_permissions.this` | `enterprise.yaml` → `enterprise_defaults.actions` | Hardcodes `default_workflow_permissions = "read"`, `can_approve_pull_request_reviews = false`, and `prevent_destroy = true`. |
| `github_enterprise_security_analysis_settings.this` | `enterprise.yaml` → `security_settings` | Enforces enterprise secret scanning, push protection, partner validity checks, and `prevent_destroy = true`. |
| `github_enterprise_actions_runner_group.this` | `enterprise.yaml` → `enterprise_defaults.actions.runner_groups[*]` | Hardcodes `allows_public_repositories = false`, scopes `selected_organization_ids`, and supports workflow restrictions. |

## REST API Reconciler Bridge (`scripts/reconcile_rest_dials.py`)

Enterprise-level Copilot policy ceilings, Codespaces policy ceilings, and per-organization metered billing budgets (`copilot_dials`, `codespaces_dials`, `billing_budgets`) are validated by JSON Schema, OPA Rego, and `scripts/validate_config.py`, and audited/enforced against GitHub REST endpoints by [`scripts/reconcile_rest_dials.py`](../../scripts/reconcile_rest_dials.py).
