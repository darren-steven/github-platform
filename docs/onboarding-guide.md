# Contributor & Maintainer Guide (`GHEC-IaC`)

This guide explains how to manage GitHub Organizations, Teams, and Repositories safely through YAML in `config/`.

---

## 1. Choose Your Path

| Role | What You Edit | What You Need to Know |
| :--- | :--- | :--- |
| **Maintainer / Contributor** | `config/orgs/<org>/repos/<domain>.yaml`, `config/orgs/<org>/teams.yaml` | YAML configuration only. Use IDE autocomplete powered by JSON Schemas and run `./scripts/validate.sh` before opening a PR. |
| **Organization / Platform Admin** | `config/orgs/<org>/org.yaml`, `config/enterprise.yaml`, `modules/`, `environments/`, `schemas/`, `policies/`, `scripts/`, `.agents/`, `.github/`, `AGENTS.md`, `GEMINI.md` | JSON Schema, OPA/Rego, OpenTofu HCL, REST reconciler workflows, and enterprise governance guardrails. |

---

## 2. Common Day-to-Day Tasks

### A. Add a New Repository to an Existing Domain

1. Open the domain file for your area (for example, [`config/orgs/taswater/repos/platform.yaml`](../config/orgs/taswater/repos/platform.yaml) or [`config/orgs/taswater/repos/digital-delivery.yaml`](../config/orgs/taswater/repos/digital-delivery.yaml)).
2. Append your repository under `repositories:`. Because `archetype`, `topics`, and `team_access` are already set in the file's `defaults:` block, you only need to specify what is unique to your repo (add `environments:` **only** if the repository deploys via GitHub Actions Deployment Environments):
   ```yaml
   - name: "leak-detection-service"
     description: "Acoustic sensor ingestion service for pipeline leak detection."
     required_status_checks:
       - "ci / build-and-test"
   ```
3. If your repository handles regulated data (e.g., PCI, identity, financial, or SCADA/OT control), set `archetype: "regulated-workload"`.
4. Run `./scripts/validate.sh` to verify your changes. (If adopting a repository that already exists in `inventory/<org>.inventory.json`, also run `python3 scripts/generate_imports.py --org <org>`.)

### B. Create a New Domain Repository File

1. Copy an existing domain file to `config/orgs/<org>/repos/<your-domain-key>.yaml` (the filename must be lowercase and match `domain.key`).
2. Set the `defaults:` block with your domain's default `archetype`, `topics`, `team_access` (referencing team slugs from `config/orgs/<org>/teams.yaml`), and optional `environments` (only if repos in this domain actively use GitHub Deployment Environments).
3. Add your repositories under `repositories:` and run `./scripts/validate.sh`.

### C. Add or Update a GitHub Team

1. Open `config/orgs/<org>/teams.yaml` (e.g., [`config/orgs/taswater/teams.yaml`](../config/orgs/taswater/teams.yaml)).
2. Add your team with a unique lowercase kebab-case `slug`, `name`, `description`, `privacy: "closed"`, `role_tier`, optional `parent_team`, optional `maintainers`/`members`, and optional audit-only Entra ID `idp_group_id`.
3. Reference that `slug` in your domain repository file's `team_access` or `environments[].approver_teams` (or in `org.yaml` under `copilot_dials.assigned_teams` / `codespaces_dials.allowed_teams`; `codeowners_teams` is schema/referential metadata only).
4. Run `./scripts/validate.sh`.

---

## 3. Using AI Assistants Safely (Google Gemini & GitHub Copilot)

This repository includes **6 unified AI skills** in `.agents/skills/` shared across **Google Gemini (Antigravity)** and **GitHub Copilot**:

| Goal | Example Prompt | Skill |
| :--- | :--- | :--- |
| **Change a repo, domain, or org dial** | *"Set `min_reviewers` to 3 on `customer-interaction-eapi-v1` and require squash merge only."* | `adjust-org-dial` |
| **Onboard a new repo, domain, or team** | *"Add a new `standard-microservice` repo called `meter-reads-api` to `digital-delivery` in `taswater`."* | `onboard-project` |
| **Understand why validation failed** | *"Explain why `./scripts/validate.sh` failed and show me how to fix it."* | `explain-policy-failure` |
| **Expose a new dial (Platform Engineers)** | *"Expose a new bounded dial for `allow_update_branch` across schema, policy, HCL, and docs."* | `create-baseline-dial` |
| **Author or refactor OpenTofu modules** | *"Add a new GitHub Ruleset parameter to `modules/domain-repositories/` following Tier 1 HCL rules."* | `author-github-module` |
| **Review a plan or plan a wave apply** | *"Explain the OpenTofu plan output and how to apply this safely in targeted waves."* | `review-terraform-plan` |

---

## 4. From Pull Request Plan to Gated Apply

1. **On Pull Requests ([`ci-validate-plan.yml`](../.github/workflows/ci-validate-plan.yml))**:
   - Always runs `./scripts/validate.sh`. When `vars.TOFU_PLAN_ENABLED == 'true'` on same-repo PRs, it also runs `scripts/reconcile_rest_dials.py --org taswater --check`, generates read-only `tofu plan` artifacts for both `taswater` and `enterprise`, and checks them with `scripts/validate_tfplan.py --mode plan` (hard-blocking destructive deletes, self-lockouts, or Tier 1 violations while summarizing blast radius in the job summary).
2. **On Production Rollout ([`cd-apply.yml`](../.github/workflows/cd-apply.yml))**:
   - Platform Admins trigger the two-stage saved-plan workflow from `main`, gated by `@taswater/platform-admins` approval in `apply-taswater` or `apply-enterprise` *(note: live mutation commands remain commented/echo-locked in dry-run mode until Phase 2 cutover)*.
   - Changes touching `> 25` resources (such as initial org onboarding) are rolled out in **targeted `-target` waves** (`module.teams` → `github_repository` → `module.org_baseline` → `github_repository_dependabot_security_updates` / `github_team_repository` → `github_repository_ruleset`). See the [Gated Apply & Wave Rollout Guide](./apply-rollout-guide.md).
