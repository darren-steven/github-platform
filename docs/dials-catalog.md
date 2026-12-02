# GitHub Enterprise Cloud Baseline & Dials Catalog

This catalog documents every governance control managed in `config/`, classified into:

- **Tier 1 — Immutable Baselines**: Locked by JSON Schemas (`schemas/`), OPA/Python policies (`policies/`, `scripts/`), OpenTofu HCL (`modules/`), the Plan Safety Firewall (`scripts/validate_tfplan.py`), and the REST reconciler (`scripts/reconcile_rest_dials.py`). Cannot be weakened via YAML configuration.
- **Tier 2 — Bounded Dials**: Exposed in `config/**/*.yaml` and constrained within safe security and FinOps bounds.
- **Tier 3 — Self-Service Catalogs**: Teams (`teams.yaml`) and domain-grouped repositories (`repos/<domain>.yaml`).

> **Note on REST Reconciler Dry-Run Lock**: Controls enforced via [`scripts/reconcile_rest_dials.py`](../scripts/reconcile_rest_dials.py) actively audit live drift in `--check` mode today; mutating HTTP calls inside `--apply` remain safety-commented (`[DRY-RUN]`) until Phase 2 cutover.

---

## 1. Tier 1: Immutable Baselines (Locked in Schemas, Policies & Engine)

| Domain | Control / Invariant | Enforced Value | Enforcing Layer | Security Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Enterprise Security** | `enforce_saml_sso` | `true` | `enterprise.schema.json` & `ENT-BASELINE-001` *(policy assertion; never mutated by IaC)* | Asserts Entra ID SAML/OIDC authentication across the enterprise without risking IdP lockout. |
| **Public Repo Block** | `members_can_create_public_repositories` | `false` | `enterprise.schema.json`, `ENT-BASELINE-002`, `org-baseline` HCL, `validate_hcl.py`, `PLAN-SAFE-003` | Prevents accidental public exposure of intellectual property or source code. |
| **GitHub Pages** | `members_can_create_public_pages` | `false` | `org-baseline` HCL & `validate_hcl.py` | Prevents public website publication even from private/internal repositories. |
| **Org Destructive Click-Ops** | `members_can_change_repo_visibility`, `members_can_delete_repositories`, `members_can_delete_issues` | `false`, `false`, `false` | `scripts/reconcile_rest_dials.py` (`PATCH /orgs/{org}`) | Ensures repository lifecycle and visibility changes happen solely via reviewed IaC. |
| **Repository Lifecycle** | `visibility`, `archive_on_destroy`, `prevent_destroy` | `"private"` / `"internal"`, `true`, `true` | `domain-repos.schema.json`, `domain-repositories` HCL, `validate_hcl.py`, `PLAN-SAFE-001/003` | Blocks public repos and prevents destructive repository/team/settings deletion in plans. |
| **Team Privacy & Access** | `teams[].privacy` & `team_access[].permission` | `"closed"`; `"pull"`, `"triage"`, `"push"`, `"maintain"` | `teams.schema.json`, `domain-repos.schema.json`, HCL validations, `PLAN-SAFE-003` | Standardizes visible org team hierarchy and blocks repo `"admin"` access so rulesets stay governed. |
| **Branch & Tag Rulesets** | `dismiss_stale_reviews`, `require_last_push_approval`, `deletion`, `non_fast_forward` | `true` on `~DEFAULT_BRANCH` & `refs/tags/v*` | `enterprise.schema.json`, `ENT-BASELINE-008`, `REPO-POLICY-002/008`, `branch_protection.tf` | Enforces four-eyes PR review on `~DEFAULT_BRANCH` and blocks force-pushes or `refs/tags/v*` hijacking. |
| **GitHub Actions & Runners** | `default_workflow_permissions`, `can_approve_pull_request_reviews`, `allow_public_repositories` | `"read"`, `false`, `false` | `org.schema.json`, `ENT-BASELINE-007`, `ORG-BASELINE-006/007`, HCL, `validate_hcl.py` | Scopes `GITHUB_TOKEN` to read-only, blocks workflow PR self-approval, and blocks public runner groups. |
| **Control-Plane Safety** | `platform-github` Actions & active state | Cannot disable or archive | `validate_config.py` (`ORG-ACTIONS-005`) & `terraform_plan_guardrails.rego` (`PLAN-SAFE-002`) | Prevents CI/CD control-plane self-lockout. |
| **Advanced Security** | `secret_scanning`, `secret_scanning_push_protection`, `dependabot_alerts` | `true` (non-sandbox) | `repo_guardrails.rego` (`REPO-POLICY-003`), `enterprise-baseline` & `domain-repositories` HCL | Blocks credential leaks at push time and tracks vulnerable dependencies. |
| **Deployments** | Approval-gated envs (`prod`/`production`/`prd` & any `require_approval: true`) | `approver_teams` non-empty, `prevent_self_review = true`, `can_admins_bypass = false` | `REPO-POLICY-004/005`, `environments.tf` & `validate_hcl.py` | Requires designated team approval and prevents deployers or admins from bypassing gates. |
| **Secrets Management** | Plain-text secrets in `environment_variables` | Blocked (`REPO-POLICY-007`) | `repo_guardrails.rego` & `validate_config.py` | Prevents credentials in YAML; mandates GitHub Encrypted Secrets / Azure Key Vault OIDC. |

---

## 2. Tier 2: Exposed Organization Dials (`config/orgs/<org>/org.yaml`)

> **Approval Requirement**: Changes to `config/orgs/<org>/org.yaml` affect the entire GitHub Organization and require **Platform Admin** review.

| YAML Path | Type | Schema Default | Allowed Bounds | Enforcement Engine & Notes |
| :--- | :--- | :--- | :--- | :--- |
| `organization.{slug, name, description, billing_email}` | `string` | *(required)* | Lowercase `slug`; valid email | OpenTofu (`github_organization_settings`): Core organization profile metadata. |
| `organization.default_archetype` | `string` | `"standard-microservice"` | `"standard-microservice"`, `"regulated-workload"`, `"shared-library"`, `"sandbox"` | OpenTofu (`config-resolver`): Fallback archetype when omitted at domain and repo levels. |
| `security_dials.members_can_create_private_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Unmanaged private repo creation. |
| `security_dials.members_can_create_internal_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Unmanaged internal repo creation. |
| `security_dials.members_can_fork_private_repositories` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Private/internal repository forking. |
| `security_dials.members_can_invite_outside_collaborators` | `boolean` | `false` | `true` / `false` | REST Reconciler: Audits/blocks guest collaborators that bypass `teams.yaml` and consume GHEC seats. |
| `security_dials.members_can_create_private_pages` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Controls private/internal GitHub Pages sites. |
| `security_dials.deploy_keys_enabled_for_repositories` | `boolean` | `false` | `true` / `false` | REST Reconciler: Audits/disables SSH deploy keys in favor of short-lived GitHub App / OIDC tokens. |
| `security_dials.web_commit_signoff_required` | `boolean` | `false` | `true` / `false` | OpenTofu (`github_organization_settings`): Requires DCO sign-off on web-based commits. |
| `security_dials.dependency_graph_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables Dependency Graph on new repos. |
| `security_dials.dependabot_alerts_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables Dependabot vulnerability alerts on new repos. |
| `security_dials.dependabot_security_updates_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables automated Dependabot PRs on new repos. |
| `security_dials.secret_scanning_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables GHAS & secret scanning on new repos. |
| `security_dials.secret_scanning_push_protection_enabled_for_new_repositories` | `boolean` | `true` | `true` / `false` | OpenTofu (`github_organization_settings`): Enables secret push protection on new repos. |
| `security_dials.secret_scanning_validity_checks_enabled` | `boolean` | `true` | `true` / `false` | REST Reconciler: Verifies whether detected partner tokens are actively live. |
| `actions_dials.allowed_actions` | `string` | `"selected"` | `"selected"`, `"local_only"` | OpenTofu (`github_actions_organization_permissions`): Restricts third-party Actions. |
| `actions_dials.allow_github_owned_actions` & `allow_verified_creator_actions` | `boolean` | `true`, `true` | `true` / `false` | OpenTofu (`github_actions_organization_permissions`): Allowed action categories when `"selected"`. |
| `actions_dials.patterns_allowed` | `array<string>` | `[]` | `owner/repo(@ref\|*)` patterns | OpenTofu: Explicit third-party Action allowlist (`taswater` sets `["opentofu/setup-opentofu@*"]`). |
| `actions_dials.enabled_repositories` & `enabled_repository_names` | `string` / `array` | `"all"` / `[]` | `"all"`, `"none"`, `"selected"` (`ORG-ACTIONS-001..005`) | OpenTofu: Scopes which repos run Actions (`taswater` selects `platform-github`, `platform-azuredevops`). |
| `actions_dials.sha_pinning_required` | `boolean` | `true` | `true` / `false` | OpenTofu + `validate_agent_guardrails.py` (`WORKFLOW-SHA-PIN`): Requires 40-char commit SHAs. |
| `actions_dials.default_job_timeout_minutes` | `integer` | `60` | `15` .. `180` (`ORG-BASELINE-004/005`) | **Schema & Policy Baseline Only**: Validated in `org.yaml` (not exposed by GitHub Org REST/HCL APIs). |
| `actions_dials.artifact_retention_days` | `integer` | `14` | `7` .. `90` (`<= max_artifact_retention_days`) | REST Reconciler (`ORG-FINOPS-009`): Bounds Actions artifact/log storage spend. |
| `actions_dials.enforce_oidc_subject_claim_template` | `boolean` | `true` | `true` / `false` | OpenTofu: Locks OIDC subject claims to `["repo", "context", "job_workflow_ref"]`. |
| `repository_defaults.*` | `object` | `default_branch: "main"`, `min_reviewers: 2` | `min_reviewers` `2..5` (`ORG-BASELINE-001..003`) | `default_branch` feeds `config-resolver`; remaining keys are org policy baselines superseded per repo by `archetypes[*]`. |
| `runner_groups[]` | `array` | `[]` | `visibility` (`all`/`selected`), `restricted_to_workflows` (`ORG-RUNNER-001..003`) | OpenTofu (`github_actions_runner_group`): Scopes self-hosted / Larger Runners to approved repos & workflows. |

---

## 3. Tier 2 & Tier 3: Repository Archetypes, Teams & Lifecycle Dials

> **Approval Requirement**: Changes to `config/orgs/<org>/repos/<domain>.yaml` and `teams.yaml` can be approved by **Maintainers**.

| Archetype | Default Visibility | `min_reviewers` | `require_signed_commits` & `linear_history` | `protect_release_tags` | `dependabot_security_updates` & `code_scanning` | Default Features & Merge Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `standard-microservice` | `private` | `2` .. `5` (`2`) | `false`, `false` | `true` (overridable) | `true`, `true` | Issues on; squash + merge commit + auto-merge |
| `regulated-workload` | `private` | **`3` .. `5`** (`3`) | **`true`** (locked), `true` | **`true`** (`REPO-POLICY-008`) | `true`, `true` | Issues on; squash-only (`auto_merge: false`) |
| `shared-library` | `internal` | `2` .. `5` (`2`) | `false`, `true` | `true` (overridable) | `true`, `true` | Issues + Discussions on; squash + rebase + auto-merge |
| `sandbox` | `private` | `2` .. `5` (`2`) | `false`, `false` | `false` | `false`, `false` | Issues + Wiki on; CODEOWNERS/conversation gates relaxed |

### Per-Domain, Per-Repository & Team Catalog Dials

| YAML Path | Type | Allowed Bounds | Enforcement & FinOps Notes |
| :--- | :--- | :--- | :--- |
| `defaults.{archetype, visibility, topics, team_access, environments}` | `object` | Valid archetype, `"private"`/`"internal"`, valid team slugs | OpenTofu (`config-resolver`): Domain-level defaults (`topics` merges with repo `topics`; `team_access` & `environments` are overridden per repo). |
| `repositories[].archived` | `boolean` | `true` / `false` (Default: `false`) | OpenTofu (`github_repository`): Archives retired repos in place and skips sub-resources (`rulesets`, `dependabot`, `team_access`, `environments`, `variables`, `autolinks`). |
| `repositories[].default_branch` | `string` | `"main"`, `"master"` | `"main"` is standard; `"master"` emits `REPO-BRANCH-WARN-001` (`125` legacy repos in `taswater`). Not mutated on `github_repository`; rulesets bind to `~DEFAULT_BRANCH` and REST checks inspect `<default_branch>` for `CODEOWNERS`. |
| `repositories[].protect_release_tags` | `boolean` | `true` / `false` (`true` locked on `regulated-workload`) | OpenTofu (`github_repository_ruleset.release_tags`): Protects `refs/tags/v*` from deletion, force-pushes, and updates. |
| `repositories[].features.*` & `merge_strategies.*` | `object` | Booleans (`>= 1` merge strategy enabled via `REPO-POLICY-006`) | OpenTofu (`github_repository`): Toggles `has_issues`, `has_wiki`, `has_discussions`, `has_projects`, squash/merge/rebase, `allow_auto_merge`, `delete_branch_on_merge`. |
| `repositories[].branch_protection.*` & `required_status_checks` | `object` / `array` | `min_reviewers` `2..5` (`3..5` regulated); non-empty check contexts | OpenTofu (`github_repository_ruleset.default_branch`): Enforces PR reviews, CODEOWNERS, conversation resolution, signed commits, linear history, and strict status checks. |
| `repositories[].security.*` | `object` | Non-sandbox locks `secret_scanning`, `push_protection`, `dependabot_alerts` (`REPO-POLICY-003`) | OpenTofu (`github_repository` + `github_repository_dependabot_security_updates`); `code_scanning_default_setup` is audited via REST (`reconcile_rest_dials.py`). |
| `repositories[].artifact_retention_days` | `integer` | `7` .. `90` (`<= max_artifact_retention_days`, `REPO-FINOPS-001`) | REST Reconciler: Per-repository override for Actions log/artifact storage retention. |
| `repositories[].environments[]` | `array` | `name`, `require_approval`, `approver_teams`, `deployment_branch_policy` (`protected_branches` / `all`) | OpenTofu (`github_repository_environment`): `prod`/`production`/`prd` requires `require_approval: true` (`REPO-POLICY-004`). Note `description` is schema documentation only. |
| `repositories[].environment_variables` | `map<string>` | `^[A-Z][A-Z0-9_]*$`; secret names blocked (`REPO-POLICY-007`) | OpenTofu (`github_actions_variable`): Non-sensitive repository Actions variables. |
| `repositories[].jira_autolink.{project_key, browse_url}` | `object` | `^[A-Z][A-Z0-9]{1,9}$`; HTTPS URL (`REPO-JIRA-001/002`) | OpenTofu (`github_repository_autolink_reference.jira`): Links `<KEY>-<num>` references to Jira (`enterprise_defaults.jira_autolink.browse_url` fallback). |
| `repositories[].codeowners_teams` | `array` | Valid `path` (`^/.*`) & `teams` slugs | **Schema & Referential Validation Only**: Verified against `teams.yaml` (`.github/CODEOWNERS` files remain managed in repo Git trees and audited via `REPO-CODEOWNERS-MISSING`). |
| `teams[].{slug, name, description, privacy, role_tier, parent_team, maintainers, members}` | `object` | `privacy: "closed"`; `role_tier` enum | OpenTofu (`github_team.root`, `github_team.child`, `github_team_membership`). |
| `teams[].idp_group_id` | `string` (UUID) | Optional Entra ID Group Object ID | **Metadata & Audit Only**: Never mutated by OpenTofu; `reconcile_rest_dials.py` audits root-team `/external-groups` alignment in `--check` and `--apply`. |

---

## 4. Enterprise Ceilings & FinOps Metered Spend Dials (`enterprise.yaml` & `org.yaml`)

> **Approval Requirement**: Changes to `config/enterprise.yaml` or `config/orgs/<org>/org.yaml` require **Platform Admin** approval.

| YAML Path | Type | Default / Bound | Enforcement Engine & FinOps Guardrail |
| :--- | :--- | :--- | :--- |
| `security_settings.{default_repository_permission, secret_scanning_validity_checks_enabled}` | `string` / `boolean` | `"none"` (`"none"`\|`"read"`), `true` | `org-baseline` HCL (`default_repository_permission`) & `github_enterprise_security_analysis_settings` (`secret_scanning_validity_checks_enabled`). |
| `enterprise_defaults.actions.{allowed_actions, max_artifact_retention_days, runner_groups[]}` | `object` | `"selected"`, `90` (`7..90`), `[]` | `enterprise-baseline` HCL (`github_enterprise_actions_permissions`, `github_enterprise_actions_runner_group`) + retention ceiling (`ORG-FINOPS-009`, `REPO-FINOPS-001`). |
| `enterprise_defaults.{copilot, codespaces, jira_autolink}` | `object` | `enabled_for_selected_orgs`, `60m` idle, `14d` retention | Policy ceilings (`ENT-FINOPS-001`, `ORG-FINOPS-004/005`, `ENT-JIRA-001`) surfaced in `enterprise_defaults_summary` outputs. |
| `enterprise_defaults.billing.max_org_monthly_budget_usd` | `integer` | `5000` (`100` .. `50000`) | Policy Ceiling (`ORG-FINOPS-004`) capping any single monthly SKU budget entry in `org.yaml`. |
| `copilot_dials.{enabled, seat_management, assigned_teams, inactive_seat_reclamation_days, content_exclusions}` | `object` | `enabled: false`, `30` days (`14..90`) | Schema + Policy (`ORG-FINOPS-002/003/005`, `ORG-FINOPS-WARN-002`); REST Reconciler audits/flags idle seats exceeding `inactive_seat_reclamation_days`. |
| `codespaces_dials.{enabled, access_policy, allowed_teams, allowed_machine_types, default_idle_timeout_minutes, default_retention_period_days}` | `object` | `enabled: false`, `30m` (`15..60`), `14d` (`1..30`) | Policy (`ORG-FINOPS-001..005, 008`, `ORG-FINOPS-WARN-001` — requires capped `codespaces` budget when enabled); REST Reconciler checks `access_policy` on `/orgs/{org}/codespaces/access`. |
| `billing_budgets[]` | `array` | `budget_amount_usd` `10..50000` (`<= max_org_monthly_budget_usd`); `alert_recipients` (`>= 1`) | Policy (`ORG-FINOPS-004, 006..008`) + REST Reconciler (`Enhanced Billing API`): Governs `actions`, `codespaces`, `copilot`, `copilot_premium_requests`, `packages`, and `git_lfs` with `prevent_further_usage`. |
