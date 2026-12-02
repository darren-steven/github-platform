---
applyTo: "config/**/*.yaml"
---
# Configuration Layer Instructions (`config/**/*.yaml`)

When editing files inside `config/`:
1. Keep the `# yaml-language-server: $schema=...` header on line 1 of every YAML file and use lowercase filenames/slugs.
2. Check the matching schema in `schemas/` (`enterprise.schema.json`, `org.schema.json`, `teams.schema.json`, or `domain-repos.schema.json`) before adding or modifying fields.
3. Verify cross-file referential integrity:
   - Team slugs in `repos/<domain>.yaml` (`team_access`, `environments[].approver_teams`, `codeowners_teams[].teams`), `org.yaml` (`copilot_dials.assigned_teams`, `codespaces_dials.allowed_teams`), and `teams.yaml` (`parent_team`) must exist in `config/orgs/<org>/teams.yaml`.
   - Repository names in `org.yaml` (`actions_dials.enabled_repository_names`, retaining `platform-github`, and `runner_groups[].selected_repository_names`) must exist in `config/orgs/<org>/repos/*.yaml`, and `enterprise.yaml` `managed_organizations` must match `config/orgs/<org>/`.
4. Add `environments:` only when a repository or domain deploys via GitHub Deployment Environments, and never commit secrets, tokens, or passwords in `environment_variables`.
5. Run `./scripts/validate.sh` to verify JSON Schema, cross-file integrity, and OPA/Python policy compliance.
