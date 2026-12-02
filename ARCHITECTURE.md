# Architecture & Configuration Inheritance (`GHEC-IaC`)

This document explains how the declarative YAML configuration in `config/` is structured to manage **151 governed repositories** (`155` in live inventory including `3` archived) across **24 business/technical domain files** and **16 GitHub Teams** in the **`taswater`** organization (with multi-organization support under `config/orgs/<org>/`) in **GitHub Enterprise Cloud (GHEC)**.

---

## 1. High-Level Configuration Flow & Inheritance Chain

To keep day-to-day repository configuration concise and easy to navigate, settings resolve across a **layered inheritance hierarchy** implemented in [`modules/config-resolver/main.tf`](./modules/config-resolver/main.tf):

```text
1. Enterprise Baseline & Archetype Catalog (config/enterprise.yaml)
   Defines enterprise policy/FinOps ceilings and baseline archetypes:
   - standard-microservice
   - regulated-workload
   - shared-library
   - sandbox
          │
          ▼
2. Organization Dials (config/orgs/<org>/org.yaml) + Teams Catalog (config/orgs/<org>/teams.yaml)
   Sets org-wide security, GitHub Actions permissions/OIDC/retention, runner groups,
   FinOps budgets, default_archetype, repository_defaults.default_branch, and valid team slugs.
          │
          ▼
3. Domain Defaults (config/orgs/<org>/repos/<domain>.yaml -> defaults)
   Sets the domain's default archetype, default visibility, shared topics,
   default team_access matrix, and optional deployment environments.
          │
          ▼
4. Individual Repository Definition (config/orgs/<org>/repos/<domain>.yaml -> repositories[*])
   Inherits archetype security/branch/merge/feature baselines and domain defaults;
   specifies only repo-specific metadata (name, description) and optional bounded overrides.
```

> **Implementation Note (`config-resolver` Precedence)**:
> - `archetype` resolves via `repo.archetype` → `domain.defaults.archetype` → `org.organization.default_archetype`.
> - `features`, `merge_strategies`, `branch_protection`, and `security` merge directly from the resolved `enterprise.yaml -> archetypes[<archetype>]` floor with per-repository overrides (`repo.*`).
> - `default_branch` resolves via `repo.default_branch` → `org.repository_defaults.default_branch` (`"main"`), while other keys in `org.yaml -> repository_defaults` act as organization-level policy documentation validated by `org.schema.json` and `policies/org_baseline.rego`.
> - `topics` concatenates `domain.defaults.topics` + `repo.topics` (deduplicated), whereas `team_access` and `environments` replace `domain.defaults` when specified on a repository.

---

## 2. Why Domain-Grouped YAML Files?

In Azure DevOps, **Projects** acted as natural grouping containers for related repositories, teams, and environments. GitHub Enterprise Cloud has a flatter hierarchy (`Enterprise -> Organization -> Repository`).

With **151 active repositories** in `taswater` (and extensible to additional organizations under `config/orgs/<org>/`):
- **A single `repositories.yaml` per organization** (~150+ repos in one file) becomes multi-thousand-line YAML prone to merge conflicts.
- **151 separate single-repo YAML files** creates directory clutter and repeats identical `team_access` and `topics` blocks 151 times.
- **Domain-grouped files (`config/orgs/<org>/repos/<domain>.yaml`)** partition the estate into **24 domain files** (`1–62` repositories per file, such as `platform.yaml`, `digital-delivery.yaml`, `gentrack.yaml`, `scada.yaml`, and `general-services.yaml`) with a shared `defaults:` block at the top of each file. Most repositories require only `name` and `description` (plus `default_branch: master` where legacy branches are preserved).

---

## 3. Multi-Layer Validation Architecture (`./scripts/validate.sh`)

Every change to `config/`, `schemas/`, `policies/`, `modules/`, `environments/`, `scripts/`, `.agents/`, or `.github/` passes through four automated verification stages in [`scripts/validate.sh`](./scripts/validate.sh) before merge:

1. **Step `[1/4]` — Schema, Referential Integrity & Policy Engine (`scripts/validate_config.py`)**:
   - **JSON Schemas**: Validates `enterprise.yaml` ([`enterprise.schema.json`](./schemas/enterprise.schema.json)), `org.yaml` ([`org.schema.json`](./schemas/org.schema.json)), `teams.yaml` ([`teams.schema.json`](./schemas/teams.schema.json)), and `repos/*.yaml` ([`domain-repos.schema.json`](./schemas/domain-repos.schema.json)), alongside [`organization-inventory.schema.json`](./schemas/organization-inventory.schema.json) for exported inventory snapshots.
   - **Cross-File Referential Integrity**: Verifies `enterprise.yaml` `managed_organizations` and enterprise runner group orgs match `config/orgs/<org>/`; `teams.yaml` `parent_team` references exist without self-cycles; team slugs in `repos/*.yaml` (`team_access`, `environments[].approver_teams`, `codeowners_teams[].teams`) and `org.yaml` (`copilot_dials.assigned_teams`, `codespaces_dials.allowed_teams`) exist in `teams.yaml`; repository names in `org.yaml` (`actions_dials.enabled_repository_names`, including self-lockout protection for `platform-github`, and `runner_groups[].selected_repository_names`) exist in `repos/*.yaml`; and repository names are unique across all domain files in an org.
   - **Policy & FinOps Guardrails**: Enforces archetype floors (`regulated-workload` `min_reviewers >= 3`, `require_signed_commits: true`, `protect_release_tags: true`), non-sandbox GHAS (`secret_scanning`, `secret_scanning_push_protection`, `dependabot_alerts`), `require_approval: true` + `approver_teams` on `prod`/`production`/`prd` environments, Jira autolink URL/key rules, FinOps budget/retention ceilings (`ORG-FINOPS-001..009`, `REPO-FINOPS-001`), and blocks secret-like keys in `environment_variables`.
2. **Step `[2/4]` — OPA / Conftest Policy Verification (`policies/*.rego`)**:
   - Evaluates [`enterprise_baseline.rego`](./policies/enterprise_baseline.rego), [`org_baseline.rego`](./policies/org_baseline.rego), and [`repo_guardrails.rego`](./policies/repo_guardrails.rego) when `conftest` is installed (complemented by [`terraform_plan_guardrails.rego`](./policies/terraform_plan_guardrails.rego) during CI plan checks).
3. **Step `[3/4]` — Offline Regression Suites & Static HCL Guardrails (`scripts/test_*.py` & `scripts/validate_hcl.py`)**:
   - Runs unit tests for inventory/candidate generation ([`test_inventory_and_candidates.py`](./scripts/test_inventory_and_candidates.py)), REST reconciler dry-run & drift logic ([`test_reconcile_rest_dials.py`](./scripts/test_reconcile_rest_dials.py)), and the plan safety firewall ([`test_validate_tfplan.py`](./scripts/test_validate_tfplan.py)).
   - Runs [`scripts/validate_hcl.py`](./scripts/validate_hcl.py) across all `.tf` files in `modules/` and `environments/` to enforce Tier 1 HCL invariants (`archive_on_destroy = true`, `prevent_destroy = true`, `prevent_self_review`, no `public` visibility/Pages/runner groups, no `admin` team access, read-only workflow tokens), verify required `README.md`/`AGENTS.md` files, and check `tofu fmt -check` (advisory warning when unformatted).
4. **Step `[4/4]` — Unified AI Skills, Path Hygiene, SHA Pinning & CODEOWNERS (`scripts/validate_agent_guardrails.py`)**:
   - Verifies `.agents/skills/*/SKILL.md` frontmatter and required guardrail files (`AGENTS.md`, `GEMINI.md`, `config/AGENTS.md`, `.github/copilot-instructions.md`), blocks deprecated `.github/prompts/*.prompt.md` files and hardcoded local paths, enforces lowercase slugs / Windows-safe case-collision rules (`[PATH-CASE-COLLISION]`, `[PATH-UPPERCASE-SLUG]`), enforces 40-character commit SHA pinning in `.github/workflows/*.yml` (`[WORKFLOW-SHA-PIN]`), and validates `.github/CODEOWNERS` team references (`[CODEOWNERS-TEAM]`).

---

## 4. OpenTofu IaC Engine & REST Reconciler (`modules/`, `environments/`, `scripts/`)

Validated YAML configurations in `config/` are enforced through OpenTofu (`>= 1.8.0`, pinned to `1.8.2` in [`mise.toml`](./mise.toml) and CI) using `integrations/github` (`~> 6.6`, locked at `6.13.0`) alongside a Python REST reconciler for settings not yet covered by provider resources:

- **`environments/enterprise/` (`modules/enterprise-baseline/`)**: Dedicated Enterprise-scoped root stack managing `data.github_enterprise`, `data.github_organization`, `github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, `github_enterprise_security_analysis_settings`, and `github_enterprise_actions_runner_group`.
- **`environments/taswater/`**: Organization root stack resolving **795 HCL resource instances** (`408` existing resources mapped via `imports.tf` + `387` net-new rulesets, team links, teams, and environments).
- **`modules/config-resolver/`**: Pure-HCL YAML decoder and inheritance resolver feeding `org-baseline`, `teams`, and `domain-repositories`.
- **`modules/org-baseline/`**: Manages `github_organization_settings`, `github_actions_organization_permissions`, `github_actions_organization_workflow_permissions`, `github_actions_organization_oidc_subject_claim_customization_template`, and `github_actions_runner_group`.
- **`modules/teams/`**: Manages centralized `github_team` resources in two ordered passes (`root` → `child`) with `privacy = "closed"`, `prevent_destroy = true`, and optional `github_team_membership`.
- **`modules/domain-repositories/`**: Manages `github_repository` (`archive_on_destroy = true`, `prevent_destroy = true`), `github_repository_dependabot_security_updates`, `github_repository_ruleset` (`default_branch` on `~DEFAULT_BRANCH` and `release_tags` on `refs/tags/v*`), `github_team_repository`, `github_repository_environment` (`prevent_self_review`, `can_admins_bypass`), `github_actions_variable`, and `github_repository_autolink_reference` (Jira).
- **REST Governance & FinOps Reconciler (`scripts/reconcile_rest_dials.py`)**: Audits (`--check`) and previews/reconciles (`--apply`, currently safety-locked in `[DRY-RUN]` mode with mutating HTTP calls commented out) org destructive click-ops locks, outside collaborator policy, SSH deploy keys, secret scanning validity checks, Actions artifact retention, Enhanced Billing budgets, Copilot idle seats, Codespaces access policy, CodeQL default setup, missing `CODEOWNERS` files, and read-only Entra ID `idp_group_id` drift on root teams.
- **Config-Driven Alignment (`scripts/generate_imports.py` + `scripts/tofu-plan.sh`)**: Generates native OpenTofu 1.8 `import {}` blocks (`408` in `environments/taswater/imports.tf`, covering org settings ID `17115435`, Actions permissions, 15 existing teams, 151 repos, 151 Dependabot configs, 1 Jira autolink, and 87 existing team-repo links) for read-only `tofu plan` verification.
- **Plan Safety Firewall & Targeted Wave Apply (`policies/terraform_plan_guardrails.rego` + `scripts/validate_tfplan.py` + `.github/workflows/cd-apply.yml`)**: Blocks destructive deletes/replacements (`[PLAN-SAFE-001]`), control-plane self-lockouts (`[PLAN-SAFE-002]`), post-plan Tier 1 regressions (`[PLAN-SAFE-003]`), and single-apply blast radii exceeding `25` resources (`[PLAN-SAFE-004]`). Note that mutating commands in `cd-apply.yml` (`#tofu apply` and `echo python3 scripts/reconcile_rest_dials.py ... --apply`) and `reconcile_rest_dials.py` remain safety-locked until Phase 2 cutover prerequisites in [`docs/apply-rollout-guide.md`](./docs/apply-rollout-guide.md) are completed.
