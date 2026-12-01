# Module: `org-baseline`

Applies organization-wide security baselines, GitHub Actions governance policies, and runner groups from `config/orgs/<org>/org.yaml` and `config/enterprise.yaml`.

## Resources Managed

| Resource | YAML Source | Tier 1 Safeguards |
| :--- | :--- | :--- |
| `github_organization_settings.this` | `org.yaml` → `organization`, `security_dials`; `enterprise.yaml` → `security_settings` | Hardcodes `members_can_create_public_repositories = false`, `members_can_create_public_pages = false`, and `prevent_destroy = true`; wires GHAS, Dependency Graph, Dependabot security updates, and private Pages dials. |
| `github_actions_organization_permissions.this` | `org.yaml` → `actions_dials` | Restricts allowed Actions (`patterns_allowed`), SHA pinning, repository allowlists, and `prevent_destroy = true`. |
| `github_actions_organization_workflow_permissions.this` | `org.yaml` → `actions_dials` | Hardcodes `default_workflow_permissions = "read"`, `can_approve_pull_request_reviews = false`, and `prevent_destroy = true`. |
| `github_actions_organization_oidc_subject_claim_customization_template.this` | `org.yaml` → `actions_dials.enforce_oidc_subject_claim_template` | Locks OIDC claims to `["repo", "context", "job_workflow_ref"]` to prevent cloud federation spoofing. |
| `github_actions_runner_group.this` | `org.yaml` → `runner_groups[*]` | Hardcodes `allows_public_repositories = false` and wires `selected_repository_ids` + `restricted_to_workflows`. |

## REST-Reconciled & Out-of-Band Dials

Settings not exposed by `integrations/github` (`v6.13.0`) resource schemas (`members_can_invite_outside_collaborators`, `members_can_change_repo_visibility=false`, `members_can_delete_repositories=false`, `members_can_delete_issues=false`, `deploy_keys_enabled_for_repositories`, `secret_scanning_validity_checks_enabled`, `artifact_retention_days`, `billing_budgets`, `copilot_dials`, and `codespaces_dials`) are audited in CI (`--check`) and reconciled (`--apply`) by [`scripts/reconcile_rest_dials.py`](../../scripts/reconcile_rest_dials.py):
- **`enterprise.security_settings.enforce_saml_sso`**: Configured in GitHub Enterprise Cloud / Entra ID SSO settings.
- **`actions_dials.default_job_timeout_minutes`**: Enforced via reusable GitHub Actions workflow templates (`timeout-minutes`).

## Inputs & Outputs

- **Inputs**: `enterprise` and `org` (from `config-resolver`), `repository_ids_by_name` (from `domain-repositories`).
- **Outputs**: `organization_slug`, `runner_group_ids`.
