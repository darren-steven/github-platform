# GitHub Enterprise Cloud Governance & Configuration (`GHEC-IaC`)

This repository manages **GitHub Enterprise Cloud (GHEC)** organizations, teams, and repository archetypes using a declarative YAML configuration layer. **Maintainers only need to edit YAML files in `config/` and run `./scripts/validate.sh`.**

---

## Configuration Hierarchy (1 Managed Org, 16 Teams, 24 Domains, 151 Repositories)

The directory structure supports multiple organizations under `config/orgs/<org>/` and currently governs the **`taswater`** organization:

```text
config/
├── enterprise.yaml                              # Enterprise settings, FinOps ceilings & repository archetypes
└── orgs/
    └── taswater/                                # Governed GitHub Organization (numeric ID: 17115435)
        ├── org.yaml                             # Org security, Actions, OIDC, runner groups & FinOps dials
        ├── teams.yaml                           # 16 GitHub Teams (hierarchy + audit-only Entra ID group IDs)
        └── repos/                               # 24 domain-grouped files (1–62 repos per file; 151 total)
            ├── platform.yaml                    # Control-plane repos (platform-github, platform-azuredevops)
            ├── digital-delivery.yaml            # Digital Delivery domain repositories (17 repos)
            ├── gentrack.yaml                    # Gentrack domain repositories (16 repos)
            ├── scada.yaml                       # Regulated OT/SCADA workload repositories
            └── ...                              # 20 additional business & technical domain files
```

---

## For Maintainers

### Onboard or Update a Repository

1. Open the appropriate domain file in `config/orgs/<org>/repos/<domain>.yaml` (or create a new `<domain>.yaml` file—see the [Onboarding Guide](./docs/onboarding-guide.md)).
2. Because each domain file defines shared `defaults` (`archetype`, `topics`, `team_access`, and optional `environments`), adding a standard repository takes just a few lines:
   ```yaml
   - name: "my-new-service"
     description: "Backend API for water meter telemetry."
   ```
3. Keep any overrides within the bounds documented in the [Dials & Baselines Catalog](./docs/dials-catalog.md). Add `environments:` only when a repository deploys via GitHub Actions Deployment Environments.
4. Run the local validation suite:
   ```bash
   ./scripts/validate.sh
   ```

### Add or Update a GitHub Team

1. Edit `config/orgs/<org>/teams.yaml` to add or update the team's required fields (`slug`, `name`, `description`, `privacy: "closed"`, `role_tier`) and optional fields (`parent_team`, `maintainers`, `members`, and audit-only `idp_group_id`).
2. Reference the team's `slug` in `config/orgs/<org>/repos/<domain>.yaml` under `team_access` or `environments[].approver_teams` (or in `config/orgs/<org>/org.yaml` under `copilot_dials.assigned_teams` / `codespaces_dials.allowed_teams`). Note that `codeowners_teams` is currently validated as schema/referential metadata only.
3. Run `./scripts/validate.sh` to verify cross-file team slug references.

---

## Where to Go

| If you need to… | Start here |
| :--- | :--- |
| Onboard or configure a repository or deployment environment | `config/orgs/<org>/repos/<domain>.yaml` |
| Manage GitHub Teams or audit Entra ID group mappings | `config/orgs/<org>/teams.yaml` |
| Adjust organization-wide security, Actions, or FinOps settings | `config/orgs/<org>/org.yaml` |
| Inspect enterprise archetypes (`standard-microservice`, `regulated-workload`, `shared-library`, `sandbox`) | [`config/enterprise.yaml`](./config/enterprise.yaml) |
| Check allowed settings and security limits | [Dials & Baselines Catalog](./docs/dials-catalog.md) |
| Preview live GitHub drift (read-only OpenTofu plan) | [`environments/taswater/README.md`](./environments/taswater/README.md) (`./scripts/tofu-plan.sh taswater`) |
| Prepare and execute gated & targeted `tofu apply` rollout waves | [Gated Apply & Wave Rollout Guide](./docs/apply-rollout-guide.md) ([`cd-apply.yml`](./.github/workflows/cd-apply.yml)) |
| Check credentials, GitHub App scopes, and local auth setup | [Permissions & Privileged Apply Guide](./docs/permissions-and-pim.md) |
| Visually verify enforced settings in the GitHub UI | [Portal Verification Checklist](./docs/portal-check.md) |
| Explore the OpenTofu module engine & CLI scripts | [`modules/README.md`](./modules/README.md) & [`scripts/README.md`](./scripts/README.md) |
| Extract existing GitHub Enterprise config & deduce domains | [GitHub Extraction & Candidate Guide](./docs/github-extraction-guide.md) |
| Understand the repo layout and pull request workflow | [Contributor & Maintainer Guide](./docs/onboarding-guide.md) |
| Review the architecture, summary, and session journey | [Architecture Reference](./ARCHITECTURE.md), [`summary.md`](./summary.md), & [Journey Guide](./docs/session-journey.md) |
