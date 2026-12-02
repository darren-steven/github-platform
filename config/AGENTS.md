# Configuration Dials Rules (`config/`)

You are operating inside `config/`, which is the **Declarative Maintainer Surface ("The Dials")** for our GitHub Enterprise Cloud (GHEC) enterprise, organizations, teams, and repositories.

## Directory Layout

- `config/enterprise.yaml` — Enterprise settings, FinOps ceilings, managed organization list (`taswater`), and reusable repository archetypes (`standard-microservice`, `regulated-workload`, `shared-library`, `sandbox`).
- `config/orgs/<org>/org.yaml` — Organization-level security, GitHub Actions/OIDC/retention, default branch protection, runner group, Copilot, Codespaces, and metered billing budget dials.
- `config/orgs/<org>/teams.yaml` — Centralized catalog of GitHub Teams for `<org>` (`privacy: "closed"`, hierarchy, and audit-only Entra ID `idp_group_id` metadata).
- `config/orgs/<org>/repos/<domain>.yaml` — Domain-grouped repository definitions (`24` files with `1–62` repos per file in `taswater`) with shared `defaults` and per-repository overrides.

## Rules for Editing `config/**/*.yaml`

1. **Schema First**:
   - Before modifying `config/enterprise.yaml`, check [enterprise.schema.json](../schemas/enterprise.schema.json).
   - Before modifying `config/orgs/<org>/org.yaml`, check [org.schema.json](../schemas/org.schema.json).
   - Before modifying `config/orgs/<org>/teams.yaml`, check [teams.schema.json](../schemas/teams.schema.json).
   - Before modifying `config/orgs/<org>/repos/<domain>.yaml`, check [domain-repos.schema.json](../schemas/domain-repos.schema.json).
2. **Preserve Schema Directive & Lowercase Paths**:
   - Every YAML file in `config/` must keep its top-level `# yaml-language-server: $schema=...` comment and use lowercase filenames/slugs.
3. **Stay Within Bounded Dials (Tier 2) & Maintain Referential Integrity**:
   - Do not invent new YAML keys that do not exist in `schemas/`.
   - Every team slug referenced in `repos/<domain>.yaml` (`team_access`, `environments[].approver_teams`, `codeowners_teams[].teams`), `org.yaml` (`copilot_dials.assigned_teams`, `codespaces_dials.allowed_teams`), or `teams.yaml` (`parent_team`) must exist in that organization's `teams.yaml`.
   - Every repository referenced in `org.yaml` (`actions_dials.enabled_repository_names`, which must retain `platform-github`, and `runner_groups[].selected_repository_names`) must exist in `repos/*.yaml`, and `enterprise.yaml` `managed_organizations` must match `config/orgs/<org>/`.
   - Configure `environments:` only on repositories or domains that actively use GitHub Deployment Environments.
   - If a maintainer wants a setting outside the allowed bounds (e.g., `min_reviewers: 1`, `visibility: public`, or `permission: admin`), explain that the value is blocked by the enterprise baseline and offer the nearest compliant value.
   - **Never** edit `schemas/` or `policies/` just to make an out-of-bounds YAML value pass validation.
4. **Validate Before Completing**:
   - Run `./scripts/validate.sh` after any edit in `config/`.
