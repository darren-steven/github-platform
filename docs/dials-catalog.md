# GitHub Enterprise Cloud Baseline & Dials Catalog

This catalog documents every governance control managed in `config/`, classified into:

- **Tier 1 — Immutable Baselines**: Locked by JSON Schemas (`schemas/`), OPA/Python policies (`policies/`, `scripts/`), OpenTofu HCL (`modules/`), and the REST reconciler (`scripts/reconcile_rest_dials.py`). Cannot be weakened via YAML configuration.
- **Tier 2 — Bounded Dials**: Exposed in `config/**/*.yaml` and constrained within safe security and FinOps bounds.
- **Tier 3 — Self-Service Catalogs**: Teams (`teams.yaml`) and domain-grouped repositories (`repos/<domain>.yaml`).

---

## 1. Tier 1: Immutable Baselines (Locked in Schemas, Policies & Engine)

| Domain | Control / Invariant | Enforced Value | Enforcing Layer | Security Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Enterprise Security** | `enforce_saml_sso` | `true` | `enterprise.schema.json` & `ENT-BASELINE-001` | Mandates Entra ID SAML/OIDC authentication across the enterprise. |
| **Enterprise Security** | `members_can_create_public_repositories` | `false` | `enterprise.schema.json`, `ENT-BASELINE-002` & `org-baseline` HCL | Prevents accidental public exposure of intellectual property or source code. |
| **GitHub Pages** | `members_can_create_public_pages` | `false` | `org-baseline` HCL & `validate_hcl.py` | Prevents public website publication even from private/internal repositories. |
| **Org Destructive Click-Ops** | `members_can_change_repo_visibility`, `members_can_delete_repositories`, `members_can_delete_issues` | `false`, `false`, `false` | `scripts/reconcile_rest_dials.py` (`PATCH /orgs/{org}`) | Ensures repository lifecycle and visibility changes happen solely via reviewed IaC. |
| **Repository Visibility** | `visibility` & `archive_on_destroy` | `"private"` / `"internal"`, `true` | `domain-repos.schema.json` & `domain-repositories` HCL | Blocks public repos and archives removed repos instead of deleting Git history. |
| **Repository Access** | `team_access[].permission` | `"pull"`, `"triage"`, `"push"`, `"maintain"` | `domain-repos.schema.json` & HCL validation | Blocks repository `"admin"` permissions for teams so rulesets remain governed by IaC. |
| **Branch & Tag Rulesets** | `dismiss_stale_reviews`, `require_last_push_approval`, `protect_release_tags` | `true`, `true`, `true` (non-sandbox) | `enterprise.schema.json`, `ENT-BASELINE-008` & `branch_protection.tf` | Enforces four-eyes PR review on `~DEFAULT_BRANCH` and blocks `refs/tags/v*` hijacking. |
| **GitHub Actions** | `default_workflow_permissions` & `can_approve_pull_request_reviews` | `"read"`, `false` | `org.schema.json`, `ENT-BASELINE-007`, `ORG-BASELINE-006/007` & HCL | Scopes `GITHUB_TOKEN` to read-only at both enterprise and org levels; workflows cannot approve PRs. |
| **Advanced Security** | `secret_scanning`, `secret_scanning_push_protection`, `dependabot_alerts` | `true` (non-sandbox) | `repo_guardrails.rego` (`REPO-POLICY-003`) & Enterprise GHAS HCL | Blocks credential leaks at push time and tracks vulnerable dependencies. |
| **Deployments** | Production Approval (`prod`) & `prevent_self_review` | `require_approval: true`, `prevent_self_review = true`, `can_admins_bypass = false` | `REPO-POLICY-004/005`, `environments.tf` & `validate_hcl.py` | Requires designated maintainer team approval and prevents deployers from approving their own runs. |
| **Secrets Management** | Plain-text secrets in `environment_variables` | Blocked (`REPO-POLICY-007`) | `repo_guardrails.rego` & `validate_config.py` | Prevents credentials in YAML; mandates GitHub Encrypted Secrets / Azure Key Vault OIDC. |

---

## 2. Tier 2: Exposed Organization Dials (`config/orgs/<org>/org.yaml`)

> **Approval Requirement**: Changes to `config/orgs/<org>/org.yaml` affect the entire GitHub Organization and require **Platform Admin** review.

| YAML Path | Type | Default | Allowed Bounds | Enforcement Engine & Blast Radius |
| :--- | :--- | :--- | :--- | :--- |
| `organization.default_archetype` | `string` | `"standard-microservice"` | `"standard-microservice"`, `"regulated-workload"`, `"shared-library"`, `"sandbox"` | OpenTofu (`config-resolver`): Default archetype for org repositories. |
| `security_dials.members_can_create_private_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Unmanaged private repo creation. |
| `security_dials.members_can_create_internal_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Unmanaged internal repo creation. |
| `security_dials.members_can_fork_private_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Private/internal repository forking. |
| `security_dials.members_can_invite_outside_collaborators` | `boolean` | `false` | `true` / `false` | REST Reconciler: Blocks guest collaborators that bypass `teams.yaml` and consume GHEC seats. |
| `security_dials.members_can_create_private_pages` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Controls private/internal GitHub Pages sites. |
| `security_dials.deploy_keys_enabled_for_repositories` | `boolean` | `false` | `true` / `false` | REST Reconciler: Disables SSH deploy keys in favor of short-lived GitHub App / OIDC tokens. |
| `security_dials.dependency_graph_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables Dependency Graph on new repos. |
| `security_dials.dependabot_security_updates_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables automated Dependabot PRs on new repos. |
| `security_dials.secret_scanning_validity_checks_enabled` | `boolean` | `true` | `true` / `false` | REST Reconciler: Verifies whether detected partner tokens are actively live. |
| `actions_dials.allowed_actions` | `string` | `"selected"` | `"selected"`, `"local_only"` | OpenTofu (`github_actions_organization_permissions`): Restricts third-party Actions. |
| `actions_dials.patterns_allowed` | `array<string>` | `["opentofu/setup-opentofu@*"]` | Valid `owner/repo@*` patterns | OpenTofu: Explicit third-party Action allowlist when `allowed_actions` is `"selected"`. |
| `actions_dials.enabled_repositories` & `enabled_repository_names` | `string` / `array` | `"selected"` | Managed repo names (`ORG-ACTIONS-001..004`) | OpenTofu: Controls which repositories may execute GitHub Actions workflows. |
| `actions_dials.sha_pinning_required` | `boolean` | `true` | `true` / `false` | OpenTofu + `validate_agent_guardrails.py`: Requires full 40-char commit SHAs on Actions. |
| `actions_dials.artifact_retention_days` | `integer` | `14` | `7` .. `90` (`<= max_artifact_retention_days`) | REST Reconciler (`ORG-FINOPS-009`): Bounds Actions artifact/log storage spend. |
| `actions_dials.enforce_oidc_subject_claim_template` | `boolean` | `true` | `true` / `false` | OpenTofu: Locks OIDC subject claims to `["repo", "context", "job_workflow_ref"]`. |
| `runner_groups[]` | `array` | `[]` | `selected_repository_names` (`ORG-RUNNER-001/003`), `selected_workflows` (`ORG-RUNNER-002`) | OpenTofu: Scopes self-hosted / Larger Runners to approved repos and workflows. |

---

## 3. Tier 2 & Tier 3: Repository Archetypes, Teams & Lifecycle Dials

> **Approval Requirement**: Changes to `config/orgs/<org>/repos/<domain>.yaml` and `teams.yaml` can be approved by **Maintainers**.

| Archetype | Default Visibility | `min_reviewers` Bound | `require_signed_commits` | `protect_release_tags` | `code_scanning_default_setup` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `standard-microservice` | `private` | `2` .. `5` (Default: `2`) | `false` (Optional) | `true` | `true` |
| `regulated-workload` | `private` | **`3` .. `5`** (Enforced >= 3) | **`true`** (Enforced) | **`true`** (Enforced) | `true` |
| `shared-library` | `internal` | `2` .. `5` (Default: `2`) | `false` (Optional) | `true` | `true` |
| `sandbox` | `private` | `2` .. `5` (Default: `2`) | `false` | `false` | `false` |

### Key Per-Repository & Team Catalog Dials

| YAML Path | Type | Allowed Bounds | Enforcement & FinOps Notes |
| :--- | :--- | :--- | :--- |
| `repositories[].archived` | `boolean` | `true` / `false` (Default: `false`) | OpenTofu (`github_repository`): Freezes retired repos in place, halting scheduled Actions and GHAS active-committer seat consumption without deleting state. |
| `repositories[].default_branch` | `string` | `"main"`, `"master"` | `"main"` is standard; `"master"` is allowed for legacy migrated repos (`REPO-BRANCH-WARN-001`). Rulesets bind to `~DEFAULT_BRANCH`. |
| `repositories[].protect_release_tags` | `boolean` | `true` / `false` (`true` required on `regulated-workload`) | OpenTofu (`github_repository_ruleset.release_tags`): Protects `refs/tags/v*` from deletion and force-updates. |
| `repositories[].artifact_retention_days` | `integer` | `7` .. `90` (`<= max_artifact_retention_days`) | REST Reconciler: Per-repository override for Actions log/artifact storage retention. |
| `repositories[].jira_autolink.project_key` | `string` | `^[A-Z][A-Z0-9]{1,9}$` | OpenTofu (`github_repository_autolink_reference`): Links `<KEY>-<num>` references to Jira. |
| `teams[].idp_group_id` | `string` (UUID) | Optional Entra ID Group Object ID | **Metadata & Audit Only**: Never mutated by OpenTofu; `reconcile_rest_dials.py --check` audits live `/external-groups` alignment. |

---

## 4. Enterprise Ceilings & FinOps Metered Spend Dials

> **Approval Requirement**: Changes to `config/enterprise.yaml` or `config/orgs/<org>/org.yaml` require **Platform Admin** approval.

| YAML Path | Type | Default / Bound | Enforcement Engine & FinOps Guardrail |
| :--- | :--- | :--- | :--- |
| `enterprise_defaults.actions.max_artifact_retention_days` | `integer` | `90` (`7` .. `90`) | Policy Ceiling (`ORG-FINOPS-009`, `REPO-FINOPS-001`) capping org/repo retention days. |
| `enterprise_defaults.billing.max_org_monthly_budget_usd` | `integer` | `5000` (`100` .. `50000`) | Policy Ceiling (`ORG-FINOPS-004`) capping any single monthly SKU budget entry. |
| `copilot_dials.inactive_seat_reclamation_days` | `integer` | `30` (`14` .. `90`) | REST Reconciler: Flags/reclaims direct Copilot seats idle beyond threshold. |
| `codespaces_dials.*` | `object` | `enabled: false`, `30m` idle, `14d` retention | Policy (`ORG-FINOPS-001`, `ORG-FINOPS-008`) + REST Reconciler: Requires capped `codespaces` budget when enabled. |
| `billing_budgets[]` | `array` | Required for `"actions"` when Actions active (`ORG-FINOPS-007`); unique `product_sku` (`ORG-FINOPS-006`) | REST Reconciler (`Enhanced Billing API`): Governs `actions`, `codespaces`, `copilot`, `copilot_premium_requests`, `packages`, and `git_lfs` with `prevent_further_usage`. |
