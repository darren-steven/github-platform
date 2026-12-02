# OpenTofu Modules (`modules/`)

This directory contains the **Hardened IaC Engine** that translates declarative YAML configurations (`config/`) into **GitHub Enterprise Cloud (GHEC)** resources using the [`integrations/github`](https://registry.opentofu.org/providers/integrations/github/latest/docs) provider (`~> 6.6`, locked to `6.13.0`).

Maintainers working on day-to-day repository or team changes only need to edit `config/`. Platform Engineers author and maintain the modules here.

---

## Module Architecture & Data Flow

```mermaid
flowchart LR
    ENTYAML["config/enterprise.yaml"]
    ORGYAML["config/orgs/&lt;org&gt;/*.yaml\nconfig/orgs/&lt;org&gt;/repos/*.yaml"]
    ENT["modules/enterprise-baseline\n(Enterprise Actions, GHAS, Runners)"]
    CR["modules/config-resolver\n(Pure HCL — Inheritance Merge)"]
    ORG["modules/org-baseline\n(Org Settings, Actions, OIDC, Runners)"]
    TEAMS["modules/teams\n(Root & Child Teams, Memberships)"]
    REPOS["modules/domain-repositories\n(Repos, Dependabot, Rulesets, Access, Envs, Vars, Jira)"]

    ENTYAML --> ENT
    ENTYAML --> CR
    ORGYAML --> CR
    CR --> ORG
    CR --> TEAMS
    CR --> REPOS
    TEAMS -->|team_ids_by_slug| REPOS
    REPOS -->|repository_ids_by_name| ORG
```

---

## Module Catalog

| Module | Responsibility | Resources & Data Sources Managed |
| :--- | :--- | :--- |
| [`config-resolver/`](./config-resolver/README.md) | Loads YAML files and resolves inheritance across `enterprise.yaml`, `org.yaml`, `teams.yaml`, and `repos/*.yaml`. | None (pure HCL data transformation). |
| [`enterprise-baseline/`](./enterprise-baseline/README.md) | Manages Enterprise-scoped resources and policy ceiling summaries from `config/enterprise.yaml`. | `data.github_enterprise`, `data.github_organization`, `github_enterprise_actions_permissions`, `github_enterprise_actions_workflow_permissions`, `github_enterprise_security_analysis_settings`, `github_enterprise_actions_runner_group` |
| [`org-baseline/`](./org-baseline/README.md) | Applies organization-wide security dials, GitHub Actions token policies, OIDC subject claim hardening, and runner groups. | `github_organization_settings`, `github_actions_organization_permissions`, `github_actions_organization_workflow_permissions`, `github_actions_organization_oidc_subject_claim_customization_template`, `github_actions_runner_group` |
| [`teams/`](./teams/README.md) | Creates centralized GitHub Teams in two passes (root teams, then child teams) and manages explicit memberships. | `github_team` (`root` & `child`), `github_team_membership` |
| [`domain-repositories/`](./domain-repositories/README.md) | Provisions repositories, Dependabot security updates, `~DEFAULT_BRANCH` & `refs/tags/v*` Repository Rulesets, team permissions, deployment environments, Actions variables, and Jira autolinks. | `github_repository`, `github_repository_dependabot_security_updates`, `github_repository_ruleset` (`default_branch` & `release_tags`), `github_team_repository`, `github_repository_environment`, `github_actions_variable`, `github_repository_autolink_reference` |

---

## Authoring Standards

1. **Enforce Tier 1 Invariants in HCL**: Use `validation {}` blocks and hardcoded baseline attributes (`archive_on_destroy = true`, `prevent_destroy = true`, `default_workflow_permissions = "read"`, `can_approve_pull_request_reviews = false`, `members_can_create_public_repositories = false`, `members_can_create_public_pages = false`, `allows_public_repositories = false`, `prevent_self_review` on approval-gated environments, no `visibility = "public"`, no `permission = "admin"`).
2. **Trace Every Resource to a YAML Dial**: Add concise inline comments above resources explaining which YAML field in `config/` controls them.
3. **Keep Modules Small & Focused**: Group related resources into logical files (`main.tf`, `branch_protection.tf`, `team_access.tf`, `environments.tf`, `actions_variables.tf`, `autolinks.tf`).
4. **Validate Before Committing**: Run `./scripts/validate.sh` from the repository root to verify static Tier 1 HCL invariants, documentation completeness, and formatting (`tofu fmt -check`).
5. **AI Coaching Skill**: Platform Engineers and AI assistants should follow [`.agents/skills/author-github-module/SKILL.md`](../.agents/skills/author-github-module/SKILL.md) and [`modules/AGENTS.md`](./AGENTS.md).
