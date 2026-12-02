# AI Guardrails: OpenTofu Modules (`modules/`)

This file scopes AI assistant behavior when reading, authoring, or refactoring HCL code inside `modules/`. It extends the root [`AGENTS.md`](../AGENTS.md).

## Non-Negotiable Rules for `modules/`

1. **Never Weaken Tier 1 Baselines in HCL**:
   - `github_repository.visibility` must NEVER allow `"public"`.
   - `github_repository.archive_on_destroy` must remain `true` and `lifecycle { prevent_destroy = true }` must remain enabled on repositories (`github_repository`), teams (`github_team.root` & `github_team.child`), and organization/enterprise baseline singletons (`github_organization_settings`, `github_actions_organization_permissions`, `github_actions_organization_workflow_permissions`, `github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, `github_enterprise_security_analysis_settings`).
   - `github_team_repository.permission` must NEVER allow `"admin"`, and `github_team` must enforce `privacy = "closed"`.
   - `github_organization_settings.members_can_create_public_repositories` and `members_can_create_public_pages` must remain `false`.
   - `github_actions_organization_workflow_permissions` and `github_enterprise_actions_workflow_permissions` must keep `default_workflow_permissions = "read"` and `can_approve_pull_request_reviews = false`.
   - `github_actions_runner_group` and `github_enterprise_actions_runner_group` must keep `allows_public_repositories = false`.
   - `github_repository_ruleset.default_branch` (`~DEFAULT_BRANCH`) must enforce `deletion = true`, `non_fast_forward = true`, `dismiss_stale_reviews_on_push = true`, `require_last_push_approval = true`, and `required_approving_review_count >= 2` (`>= 3` for `regulated-workload`); `github_repository_ruleset.release_tags` (`refs/tags/v*`) must block `deletion`, `non_fast_forward`, and `update`.
   - `github_repository_environment` must set `prevent_self_review = true` and `can_admins_bypass = false` whenever `require_approval` is `true`.
2. **Zero Secrets in HCL**:
   - Never hardcode tokens, PATs, passwords, or private keys in `.tf` files.
   - `github_actions_variable` is strictly for non-sensitive configuration variables.
3. **Documentation & Inline Clarity**:
   - Every module directory must contain an up-to-date `README.md` with purpose, inputs, outputs, and dial mappings.
   - Every resource block must have a brief header comment linking back to the corresponding YAML dial or Tier 1 baseline.
4. **Mandatory Verification**:
   - Run `./scripts/validate.sh` after any HCL change (`validate_hcl.py` hard-enforces Tier 1 HCL patterns and directory `README.md` files, and emits a formatting warning if `tofu fmt -check` detects unformatted HCL).
