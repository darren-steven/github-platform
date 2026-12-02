# Module: `domain-repositories`

Provisions and governs GitHub repositories across all domain files (`config/orgs/<org>/repos/<domain>.yaml`) using fully resolved inputs from [`modules/config-resolver`](../config-resolver/README.md).

## Requirements

- **OpenTofu**: `>= 1.8.0` (`1.8.2` pinned in [`mise.toml`](../../mise.toml))
- **Provider**: `integrations/github` `~> 6.6` (`6.13.0` locked)

## File Organization

| File | Responsibility | GitHub Resources |
| :--- | :--- | :--- |
| [`main.tf`](./main.tf) | Repository creation, visibility, `archived` lifecycle toggle, features, merge strategies, GHAS flags, and Dependabot security updates. | `github_repository.this`, `github_repository_dependabot_security_updates.this` |
| [`branch_protection.tf`](./branch_protection.tf) | Modern GitHub Repository Rulesets targeting `~DEFAULT_BRANCH` and release tags (`refs/tags/v*` when `protect_release_tags == true`). | `github_repository_ruleset.default_branch`, `github_repository_ruleset.release_tags` |
| [`team_access.tf`](./team_access.tf) | Least-privilege team permission assignments (`pull`, `triage`, `push`, `maintain`). | `github_team_repository.this` |
| [`environments.tf`](./environments.tf) | Opt-in deployment environments, reviewer gates (`prevent_self_review = true`, `can_admins_bypass = false` when `require_approval == true`), and protected-branch policies. | `github_repository_environment.this` |
| [`actions_variables.tf`](./actions_variables.tf) | Non-sensitive repository GitHub Actions variables. | `github_actions_variable.this` |
| [`autolinks.tf`](./autolinks.tf) | Optional per-repository Jira issue references using an enterprise default or repository-specific browse URL. | `github_repository_autolink_reference.jira` |

> **Archived Repository Behavior (`archived: true`)**: When a repository sets `archived: true`, `github_repository.this` archives the repository in-place while all 6 sub-resource types (`dependabot_security_updates`, `default_branch` & `release_tags` rulesets, `team_repository`, `repository_environment`, `actions_variable`, and `autolink_reference`) automatically skip archived repositories via `!try(r.archived, false)`.

## Inputs & Outputs

### Inputs

| Name | Type | Description |
| :--- | :--- | :--- |
| `repositories` | `map(object(...))` | Resolved map of repositories from `modules/config-resolver` (validated for Tier 1 visibility, reviewer, and team-permission bounds). |
| `team_ids_by_slug` | `map(string)` | Map of team `slug` → GitHub team ID from `modules/teams` used by `team_access` and `environments` reviewers. |

### Outputs

| Name | Description |
| :--- | :--- |
| `repository_names` | Sorted list of managed repository names. |
| `repository_ids_by_name` | Map of repository `name` → numeric GitHub repository ID consumed by `modules/org-baseline` (`enabled_repository_names` & `runner_groups`). |
| `resource_counts` | Summary counts across `repositories`, `rulesets`, `release_tag_rulesets`, `team_access_links`, `environments`, `actions_variables`, and `jira_autolinks`. |

## Tier 1 Safeguards Enforced in HCL

- **No Public Repositories**: Variable validation blocks `visibility == "public"`.
- **Safe Destruction (`archive_on_destroy = true` + `prevent_destroy = true`)**: `github_repository.this` blocks accidental destruction in OpenTofu plans and sets `archive_on_destroy = true` as a provider-level fallback. To retire a repo safely in YAML, set `archived: true`.
- **No Team Admin Access**: Variable validation blocks `permission == "admin"` in `team_access`.
- **Mandatory PR & Tag Ruleset Controls**: Default-branch rulesets enforce `dismiss_stale_reviews_on_push = true`, `require_last_push_approval = true`, `deletion = true`, `non_fast_forward = true`, `strict_required_status_checks_policy = true` (when status checks are configured), and `required_approving_review_count >= 2` (`>= 3` for `regulated-workload`). Release-tag rulesets block `deletion`, `non_fast_forward`, and `update` on `refs/tags/v*`.
- **Environment Self-Review Lock**: Approval-gated environments enforce `prevent_self_review = true` and `can_admins_bypass = false`.

## Notes on REST-Audited & Deferred Fields

- **`default_branch`**: Accepted on `var.repositories` for metadata/outputs (`"main"` or legacy `"master"`), while rulesets bind dynamically to `~DEFAULT_BRANCH` without force-renaming live branches via OpenTofu.
- **`artifact_retention_days` & `security.code_scanning_default_setup`**: Audited/reconciled via [`scripts/reconcile_rest_dials.py`](../../scripts/reconcile_rest_dials.py) against GitHub REST endpoints.
- **`codeowners_teams` & `environments[].description`**: Validated in YAML schemas/referential checks; `.github/CODEOWNERS` file commits via `github_repository_file` are intentionally deferred while `reconcile_rest_dials.py` audits missing `CODEOWNERS` files (`REPO-CODEOWNERS-MISSING`).
- **`jira_autolink.project_key`**: Opts a repository into a Jira autolink (`key_prefix = "<KEY>-"` → `<browse_url>/<KEY>-<num>`). Requires repository `Administration` permission (read to plan, write to apply).
