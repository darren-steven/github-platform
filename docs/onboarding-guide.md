# Contributor & Maintainer Guide (`GHEC-IaC`)

This guide explains how to manage GitHub Organizations, Teams, and Repositories safely through YAML in `config/`.

---

## 1. Choose Your Path

| Role | What You Edit | What You Need to Know |
| :--- | :--- | :--- |
| **Maintainer / Contributor** | `config/orgs/<org>/repos/<domain>.yaml`, `config/orgs/<org>/teams.yaml` | YAML configuration only. Use IDE autocomplete powered by JSON Schemas and run `./scripts/validate.sh` before opening a PR. |
| **Organization / Platform Admin** | `config/orgs/<org>/org.yaml`, `config/enterprise.yaml`, `schemas/`, `policies/`, `scripts/`, `.agents/skills/` | JSON Schema, OPA/Rego, and enterprise governance guardrails. |

---

## 2. Common Day-to-Day Tasks

### A. Add a New Repository to an Existing Domain

1. Open the domain file for your area (for example, [`config/orgs/taswater/repos/platform.yaml`](../config/orgs/taswater/repos/platform.yaml) or [`config/orgs/taswater/repos/digital-delivery.yaml`](../config/orgs/taswater/repos/digital-delivery.yaml)).
2. Append your repository under `repositories:`. Because `archetype` and `team_access` are already set in the file's `defaults:` block, you only need to specify what is unique to your repo (add `environments:` only if the repo deploys via GitHub Actions):
   ```yaml
   - name: "leak-detection-service"
     description: "Acoustic sensor ingestion service for pipeline leak detection."
     required_status_checks:
       - "ci / build-and-test"
   ```
3. If your repository handles regulated data (e.g., PCI, identity, SCADA control), set `archetype: "regulated-workload"`.
4. Run `./scripts/validate.sh` to verify your changes.

### B. Create a New Domain Repository File (for 5–15 Related Repos)

1. Copy an existing domain file to `config/orgs/<org>/repos/<your-domain-key>.yaml` (the filename must match `domain.key`).
2. Set the `defaults:` block with your domain's default `archetype`, `team_access` (referencing team slugs from `config/orgs/<org>/teams.yaml`), and optional `environments` (only if repos in this domain use GitHub Deployment Environments).
3. Add your repositories under `repositories:` and run `./scripts/validate.sh`.

### C. Add or Update a GitHub Team

1. Open `config/orgs/<org>/teams.yaml` (e.g., [`config/orgs/taswater/teams.yaml`](../config/orgs/taswater/teams.yaml)).
2. Add your team with a unique kebab-case `slug`, `name`, `description`, `privacy: "closed"`, `role_tier`, optional `parent_team`, and optional Entra ID `idp_group_id`.
3. Reference that `slug` in your domain repository file's `team_access`, `codeowners_teams`, or `environments[].approver_teams`.
4. Run `./scripts/validate.sh`.

---

## 3. Using AI Assistants Safely (Google Gemini & GitHub Copilot)

This repository includes built-in AI skills in `.agents/skills/` that work across **Google Gemini (Antigravity)** and **GitHub Copilot**:

| Goal | Example Prompt | Skill |
| :--- | :--- | :--- |
| **Change a repo, domain, or org dial** | *"Set `min_reviewers` to 3 on `customer-portal-bff` and require squash merge only."* | `adjust-org-dial` |
| **Onboard a new repo, domain, or team** | *"Add a new `standard-microservice` repo called `meter-reads-api` to `customer-channels`."* | `onboard-project` |
| **Understand why validation failed** | *"Explain why `./scripts/validate.sh` failed and show me how to fix it."* | `explain-policy-failure` |
| **Expose a new dial (Platform Engineers)** | *"Expose a new bounded dial for `allow_update_branch` across schema, policy, and docs."* | `create-baseline-dial` |
| **Review a plan or plan a wave apply** | *"Explain the OpenTofu plan output and how to apply this safely in targeted waves."* | `review-terraform-plan` |

---

## 4. From Pull Request Plan to Gated Apply

1. **On Pull Requests ([`ci-validate-plan.yml`](../.github/workflows/ci-validate-plan.yml))**:
   - Runs `./scripts/validate.sh`, generates a read-only `tofu plan`, and checks it with `scripts/validate_tfplan.py --mode plan` (hard-blocking destructive deletes, self-lockouts, or Tier 1 violations while summarizing total blast radius in the job summary).
2. **On Production Rollout ([`cd-apply.yml`](../.github/workflows/cd-apply.yml))**:
   - Platform Admins trigger the two-stage saved-plan apply from `main`, gated by `@taswater/platform-admins` approval in `apply-taswater` or `apply-enterprise`.
   - Changes touching `> 25` resources (such as initial org onboarding) are rolled out in **targeted `-target` waves** (`module.teams` → `module.org_baseline` → `github_repository` / `github_team_repository` → `github_repository_ruleset`). See the [Gated Apply & Wave Rollout Guide](./apply-rollout-guide.md).
