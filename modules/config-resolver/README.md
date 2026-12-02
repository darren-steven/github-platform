# Module: `config-resolver`

A **pure-HCL data transformation module** (creates zero GitHub resources) that loads the declarative YAML configuration for one GitHub Organization and resolves the layered inheritance chain.

## Inheritance & Field Resolution

1. **Archetype Selection**: `repo.archetype` → `domain.defaults.archetype` → `org.organization.default_archetype` (`"standard-microservice"`).
2. **Archetype-Merged Blocks (`features`, `merge_strategies`, `branch_protection`, `security`)**: Base values come from `config/enterprise.yaml` → `archetypes.<archetype>` and are overridden per repository by non-null keys in `repo.*`.
3. **Organization Fallbacks**:
   - `default_branch`: `repo.default_branch` → `org.repository_defaults.default_branch` (`"main"`). *(Other keys in `org.yaml -> repository_defaults` serve as organization-level policy baselines validated by `org.schema.json` and `policies/org_baseline.rego`.)*
   - `artifact_retention_days`: `repo.artifact_retention_days` → `org.actions_dials.artifact_retention_days`.
4. **Domain Fallbacks & Collections**:
   - `visibility`: `repo.visibility` → `domain.defaults.visibility` → `archetype.visibility`.
   - `topics`: Deduplicated union of `domain.defaults.topics` + `repo.topics`.
   - `team_access` & `environments`: `repo.*` replaces `domain.defaults.*` when set on the repository.
5. **Jira Autolinks**: Opt-in per repository when `repo.jira_autolink.project_key` is set; uses `repo.jira_autolink.browse_url` if specified, otherwise falls back to `enterprise_defaults.jira_autolink.browse_url`.

## Inputs

| Name | Type | Description |
| :--- | :--- | :--- |
| `enterprise_config_path` | `string` | Path to `config/enterprise.yaml`. |
| `org_config_dir` | `string` | Path to `config/orgs/<org>` containing `org.yaml`, `teams.yaml`, and `repos/*.yaml`. |

## Outputs

| Name | Description |
| :--- | :--- |
| `enterprise` | Decoded enterprise metadata, `managed_organizations`, `security_settings`, and `enterprise_defaults`. |
| `org` | Decoded organization metadata, `security_dials`, `actions_dials`, `repository_defaults`, `runner_groups`, `copilot_dials`, `codespaces_dials`, and `billing_budgets`. |
| `teams` | Normalized map of GitHub Teams keyed by team `slug`. |
| `repositories` | Fully merged map of repositories across all domain files, keyed by repository `name` (including resolved `jira_autolink`, `artifact_retention_days`, `protect_release_tags`, and `archived`). |
| `summary` | High-level summary (`organization`, `team_count`, `domain_count`, `repository_count`) for quick plan verification. |
