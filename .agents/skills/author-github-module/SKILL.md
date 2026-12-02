---
name: author-github-module
description: Enforces OpenTofu coding standards for GitHub Enterprise Cloud modules using the integrations/github provider, including Tier 1 HCL invariants, modern Repository Rulesets, two-pass team nesting, and directory documentation. Use this skill when writing or refactoring HCL code in modules/ or environments/.
---

# Authoring GitHub Enterprise Cloud OpenTofu Modules

Use this skill whenever creating or modifying `.tf` files inside `modules/` or `environments/`.

---

## 1. Architecture & Provider Standards

1. **Provider**: Use `integrations/github` (`~> 6.6`, locked to `6.13.0`) with OpenTofu `>= 1.8.0` (`1.8.2` pinned in `mise.toml`).
2. **Isolated Root Stacks**: Keep `environments/enterprise/` mapped to `config/enterprise.yaml` (`modules/enterprise-baseline/`) and each organization stack `environments/<org>/` mapped 1:1 to `config/orgs/<org>/`. Do not introduce multi-provider alias routing inside reusable modules.
3. **Pure-HCL Data Layer (`modules/config-resolver`)**: Keep YAML decoding and inheritance resolution isolated inside `modules/config-resolver/`. Downstream resource modules should receive clean, typed composite objects.
4. **Modern Repository Rulesets**: Use `github_repository_ruleset` targeting `~DEFAULT_BRANCH` (`default_branch`) and `refs/tags/v*` (`release_tags`) rather than legacy `github_branch_protection`.
5. **Two-Pass Team Hierarchy**: In `modules/teams`, create root teams (`parent_team == null`) before child teams (`parent_team != null`) and merge them into a unified `team_ids_by_slug` output.

---

## 2. Mandatory Tier 1 Invariants in HCL (`scripts/validate_hcl.py`)

Never weaken or omit these engine-level controls:
- **Lifecycle Deletion Guards (`prevent_destroy = true`)**:
  - Required on `github_repository`, `github_team.root`, `github_team.child`, `github_organization_settings`, `github_actions_organization_permissions`, `github_actions_organization_workflow_permissions`, `github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, and `github_enterprise_security_analysis_settings`.
- `github_repository`:
  - `validation {}` blocks `visibility == "public"`.
  - `archive_on_destroy = true` (prevents accidental permanent deletion).
- `github_team` & `github_team_repository`:
  - `privacy = "closed"` on teams; `validation {}` blocks `permission == "admin"` on repository bindings.
- `github_organization_settings`:
  - `members_can_create_public_repositories = false` and `members_can_create_public_pages = false`.
- `github_actions_organization_workflow_permissions` & `github_enterprise_actions_workflow_permissions`:
  - `default_workflow_permissions = "read"` and `can_approve_pull_request_reviews = false`.
- `github_actions_runner_group` & `github_enterprise_actions_runner_group`:
  - `allows_public_repositories = false`.
- `github_repository_ruleset`:
  - `default_branch`: `deletion = true`, `non_fast_forward = true`, `dismiss_stale_reviews_on_push = true`, `require_last_push_approval = true`, and `required_approving_review_count >= 2` (`>= 3` for `regulated-workload`).
  - `release_tags`: `deletion = true`, `non_fast_forward = true`, `update = true` on `refs/tags/v*`.
- `github_repository_environment`:
  - `prevent_self_review = true` and `can_admins_bypass = false` whenever `require_approval` is `true`.

---

## 3. Documentation & Discoverability Checklist

Before finishing any module or environment change:
1. Ensure every directory under `modules/` and `environments/` has an up-to-date `README.md` (and root `AGENTS.md` in `modules/` and `environments/`).
2. Add concise inline header comments above each resource block linking it to the YAML dial(s) it implements.
3. Run `./scripts/validate.sh` from the repository root and confirm all 4 validation stages pass (and format with `tofu fmt -recursive modules environments` when `tofu` is installed).
4. Report the **Blast Radius** (Scope, Resource Impact, Approval Requirement).
