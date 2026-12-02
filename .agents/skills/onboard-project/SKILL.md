---
name: onboard-project
description: >-
  Walks maintainers through onboarding a new GitHub repository, domain group, or team,
  configuring its governance archetype, team permissions, branch protection, CODEOWNERS,
  and deployment environments via config/orgs/<org>/repos/<domain>.yaml and teams.yaml.
  Use this skill when a user asks to create or onboard a new repository, domain, or team.
---

# Onboard a GitHub Repository, Domain, or Team (`onboard-project`)

Use this skill when a maintainer wants to onboard a new GitHub repository into an existing domain file, scaffold a new domain repository group in `config/orgs/<org>/repos/<domain>.yaml`, or register a new team in `config/orgs/<org>/teams.yaml`.

## Workflow Steps

### Step 1: Gather Required Parameters
If the user has not specified them, ask for or confirm:
1. **Target Organization**: `taswater` (or another registered slug under `config/orgs/<org>/` listed in `config/enterprise.yaml`).
2. **Target Domain File**: Existing lowercase domain file in `config/orgs/taswater/repos/` (e.g., `platform`, `digital-delivery`, `gentrack`, `api`, `dataandanalytics`, `dataops`, `customer-interaction`, `scada`, `general-services`) or a new `<domain-key>.yaml`.
3. **Governance Archetype**:
   - `standard-microservice` (Default: `private`, min 2 reviewers, squash/merge-commit, release-tag ruleset + GHAS enabled).
   - `regulated-workload` (High security: `private`, min 3 reviewers, mandatory signed commits, linear history, locked release-tag ruleset + GHAS enabled).
   - `shared-library` (Inner-source: `internal` visibility across enterprise orgs, min 2 reviewers, linear history, discussions + GHAS enabled).
   - `sandbox` (Experimentation: `private`, min 2 reviewers on `~DEFAULT_BRANCH`, wiki enabled, release-tag ruleset / CODEOWNERS / Dependabot security updates / CodeQL default setup relaxed).
4. **Teams & Optional Deployment Environments**:
   - Confirm any team slugs referenced in `team_access`, `environments[].approver_teams`, or `codeowners_teams` exist in `config/orgs/<org>/teams.yaml` (if onboarding a team, verify `schemas/teams.schema.json` required fields: `slug`, `name`, `description`, `privacy: "closed"`, `role_tier`).
   - Add `environments:` **only** when the repository or domain actively deploys via GitHub Deployment Environments (`prod`/`production`/`prd` requires `require_approval: true` and `approver_teams`).

### Step 2: Scaffold or Update YAML Configuration
- Reference [standard-microservice.yaml](./examples/standard-microservice.yaml) and [domain-repos.schema.json](../../../schemas/domain-repos.schema.json) (or [teams.schema.json](../../../schemas/teams.schema.json) for teams).
- If adding to an existing domain file, append a concise entry under `repositories:` (inheriting the domain's `defaults` block).
- If creating a new domain file `config/orgs/<org>/repos/<domain-key>.yaml` (filename must match `domain.key`), include `# yaml-language-server: $schema=../../../../schemas/domain-repos.schema.json` on line 1.
- Never store sensitive values in `environment_variables`.
- If adopting an existing live GitHub repository or team already present in `inventory/<org>.inventory.json`, run `python3 scripts/generate_imports.py --org <org>` to sync `environments/<org>/imports.tf`.

### Step 3: Run Pre-Flight Validation
1. Execute the repository validation harness:
   ```bash
   ./scripts/validate.sh
   ```
2. Confirm all 4 validation stages pass with zero errors.

### Step 4: Summarize Configured Resources & Blast Radius
Provide a clear summary including all required **Blast Radius** fields:
- **Scope**: Single repository, domain group (`1–62` repos), or organization team catalog (`organization`, `domain` file, `visibility`).
- **Resource Impact**: Net-new creation (`+`) vs. in-place adoption/update (`~`), effective archetype, default branch ruleset (`~DEFAULT_BRANCH`), team permissions, and any opt-in environments or Jira autolinks.
- **Approval Requirement**: `Maintainer` approval (for `config/orgs/<org>/repos/*.yaml` and `teams.yaml`).
