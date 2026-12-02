# AI Agent Guardrails & Operating Rules (`GHEC-IaC`)

Welcome to the **GitHub Enterprise Cloud Infrastructure-as-Code (`GHEC-IaC`)** repository.
This file (`AGENTS.md`) is the **canonical source of truth** for AI assistants operating in this repository, including **Google Gemini (Antigravity / Gemini CLI)** and **GitHub Copilot (VS Code / Coding Agent)**.

---

## 1. Core Architectural Philosophy: "Hardened Engine, Simple Dials"

This repository governs **GitHub Enterprise Cloud (GHEC)** (`enterprise: taswater`; currently `1` managed organization `taswater`, `16` teams, `24` domain files, and `151` repositories, with multi-org support under `config/orgs/<org>/`) using a declarative **YAML Configuration Layer** (`config/`) validated by **JSON Schemas** (`schemas/`), **OPA/Python Policy Guardrails** (`policies/`, `scripts/`), **OpenTofu HCL** (`modules/`, `environments/`), and a **REST Governance/FinOps Reconciler** (`scripts/reconcile_rest_dials.py`).

To support maintainers of varying skill levels safely, all settings are divided into three strict tiers:

1. **Tier 1 — Immutable Baseline (Locked in `schemas/`, `policies/`, `modules/`, & `scripts/`)**:
   - Mandatory enterprise and organization security and governance invariants enforced by code.
   - Examples: No public repositories (`visibility` restricted to `private` or `internal`), SAML/Entra ID SSO asserted, no repository `admin` permission granted to teams in YAML, `privacy: "closed"` on teams, mandatory pull request reviews on `~DEFAULT_BRANCH` (`min_reviewers >= 2`, supporting `main` or legacy `master`), `dismiss_stale_reviews: true`, `require_last_push_approval: true`, immutable `refs/tags/v*` release tags on non-sandbox archetypes, read-only default `GITHUB_TOKEN` workflow permissions, `prevent_destroy = true` + `archive_on_destroy = true` lifecycle locks, mandatory Dependabot alerts + secret scanning + push protection on non-sandbox archetypes, `prevent_self_review = true` + `can_admins_bypass = false` on approval-gated environments, and no plain-text secrets in environment variables.
   - **No YAML dial exists to disable Tier 1 controls.**
2. **Tier 2 — Bounded Dials (Exposed in `config/**/*.yaml`, Constrained by `schemas/` & `policies/`)**:
   - Safe configuration parameters that maintainers and admins can tune within approved boundaries.
   - Examples: `min_reviewers` (`2` to `5`; `3` to `5` for `regulated-workload`), merge strategy toggles (`allow_squash_merge`, `allow_merge_commit`, `allow_rebase_merge`, `allow_auto_merge`, `delete_branch_on_merge`), repository feature toggles (`has_issues`, `has_wiki`, `has_discussions`, `has_projects`), Actions allowlists & `artifact_retention_days` (`7` to `90`), `default_job_timeout_minutes` (`15` to `180`), FinOps `copilot_dials` / `codespaces_dials` / `billing_budgets`, Jira autolinks, and status check requirements.
3. **Tier 3 — Self-Service Catalogs (Exposed in `config/orgs/<org>/teams.yaml` & `config/orgs/<org>/repos/<domain>.yaml`)**:
   - Declarative management of GitHub Teams (with parent/child hierarchy and audit-only Entra ID `idp_group_id` metadata) and domain-grouped repositories inheriting from enterprise archetypes (`standard-microservice`, `regulated-workload`, `shared-library`, `sandbox`).

---

## 2. Non-Negotiable AI Guardrails

### Guardrail 1: Never Weaken the Engine to Satisfy a Dial Request
- When a user asks to configure a repository, domain, team, or organization setting, treat it as a **Maintainer / Config task** targeting `config/`.
- **NEVER** modify `schemas/`, `policies/`, `modules/`, or `scripts/` to bypass a validation error, lower a minimum security bound (e.g., changing `min_reviewers >= 2` to `>= 1`), or disable a Tier 1 baseline control unless the user **explicitly** states they are performing a **Platform Baseline Change** and confirms the security trade-off.
- If a user asks for a setting that violates a Tier 1 invariant or Tier 2 bound (for example, *"make this repository public"*, *"grant team admin access"*, or *"set minimum reviewers to 1"*), **stop and explain**:
  1. Which baseline invariant or dial bound blocks the request.
  2. Why the invariant exists.
  3. The closest compliant configuration available in `config/`.

### Guardrail 2: Zero Secrets & Zero Hardcoded Credentials
- Never write Personal Access Tokens (PATs), GitHub App private keys, Entra ID client secrets, or raw secret values into `.yaml`, `.tf`, `.tfvars`, or shell scripts.
- Repository `environment_variables` in YAML are strictly for non-sensitive configuration; any sensitive values must be managed via GitHub Encrypted Secrets or Azure Key Vault OIDC federation.

### Guardrail 3: Explicit Blast-Radius Reporting
- Before finalizing any change to `config/enterprise.yaml`, `config/orgs/<org>/org.yaml`, `config/orgs/<org>/teams.yaml`, `config/orgs/<org>/repos/<domain>.yaml`, `modules/`, or `environments/`, explicitly state the **Blast Radius** in your response:
  - **Scope**: Single repository, domain group (`1–62` repos in `taswater`), organization-wide, or enterprise-wide.
  - **Resource Impact**: In-place policy/configuration update vs. net-new creation vs. state archival/detachment.
  - **Approval Requirement**: Whether the modified path requires **Platform Admin** approval (`config/enterprise.yaml`, `config/orgs/<org>/org.yaml`, `modules/`, `environments/`, `schemas/`, `policies/`, `scripts/`, `.agents/`, `.github/`, `AGENTS.md`, `GEMINI.md`) or **Maintainer** approval (`config/orgs/<org>/repos/*.yaml`, `config/orgs/<org>/teams.yaml`).

### Guardrail 4: Mandatory Verification Loop
- After making any change to `config/`, `schemas/`, `policies/`, `modules/`, `environments/`, `scripts/`, `.agents/`, or `.github/`, you **must** run `./scripts/validate.sh` before declaring the task complete.
- Never claim a configuration is valid until all 4 validation stages (JSON Schema + cross-file/policy checks, Rego policies, unit tests + static HCL invariants, and AI skill/SHA-pin/path/CODEOWNERS checks) pass.

---

## 3. Repository Navigation & Persona Boundaries

| Directory / Path | Primary Persona | Allowed Routine Operations | Restricted Operations |
| :--- | :--- | :--- | :--- |
| `config/enterprise.yaml` | **Platform Engineers** | Manage enterprise baselines, FinOps ceilings, managed org list, and reusable repository archetypes. | Weakening Tier 1 security settings or archetype floors. |
| `config/orgs/<org>/org.yaml` | **Org / Platform Admins** | Edit organization security, Actions/OIDC, runner group, Copilot, Codespaces, and billing budget dials. | Adding undocumented keys not present in `schemas/org.schema.json`. |
| `config/orgs/<org>/teams.yaml` | **All Maintainers** | Add/update GitHub teams, parent/child hierarchy, and audit-only Entra ID `idp_group_id` metadata. | Duplicating team slugs, using `privacy != "closed"`, or referencing non-existent parent teams. |
| `config/orgs/<org>/repos/<domain>.yaml` | **All Maintainers** | Onboard repositories, set archetypes, map team access, and configure opt-in environments or Jira autolinks. | Granting `admin` team permissions, making repos `public`, or referencing unknown teams. |
| `schemas/` | **Platform Engineers** | Add or update JSON Schema definitions when exposing a new bounded dial. | Relaxing `minimum`/`maximum`/`enum` security bounds without updating `policies/`. |
| `policies/` | **Platform Engineers** | Add or update OPA/Conftest Rego policies enforcing enterprise, org, repo, and OpenTofu plan rules. | Deleting or weakening `deny` rules to silence failing checks. |
| `modules/` | **Platform Engineers** | Author reusable OpenTofu modules (`config-resolver`, `enterprise-baseline`, `org-baseline`, `teams`, `domain-repositories`). | Weakening Tier 1 HCL validations, disabling `archive_on_destroy` / `prevent_destroy`, or omitting module `README.md` files. |
| `environments/` | **Platform Engineers** | Manage `environments/enterprise/` and per-organization `environments/<org>/` root stacks + `imports.tf` alignment. | Running local `tofu apply` (use gated `cd-apply.yml` waves in Phase 2) or committing `*.tfstate` files. |
| `.agents/skills/` | **Platform Engineers** | Author canonical AI skills (`SKILL.md`) shared across Gemini and GitHub Copilot. | Creating legacy `.github/prompts/*.prompt.md` files or embedding local machine paths. |

---

## 4. Available AI Skills & Workflows

Both **Google Gemini (Antigravity)** and **GitHub Copilot** natively discover Agent Skills (`SKILL.md`) in `.agents/skills/`:

1. **[adjust-org-dial](.agents/skills/adjust-org-dial/SKILL.md)**: Safely inspect and modify an exposed enterprise, organization, domain, or repository dial in `config/` within schema bounds.
2. **[onboard-project](.agents/skills/onboard-project/SKILL.md)**: Onboard a new repository, domain group, or team in `config/orgs/<org>/` using an approved repository archetype.
3. **[create-baseline-dial](.agents/skills/create-baseline-dial/SKILL.md)**: End-to-end platform engineering workflow to expose a new bounded dial across JSON Schema, OPA policy, HCL/REST engine, validation scripts, and documentation.
4. **[author-github-module](.agents/skills/author-github-module/SKILL.md)**: Standards for authoring GitHub Enterprise Cloud OpenTofu modules in `modules/` and `environments/`.
5. **[review-terraform-plan](.agents/skills/review-terraform-plan/SKILL.md)**: Guided coaching workflow for running `./scripts/tofu-plan.sh`, interpreting `+`/`~`/`-`/`import` diffs, and aligning drift or planning `-target` waves.
6. **[explain-policy-failure](.agents/skills/explain-policy-failure/SKILL.md)**: Run `./scripts/validate.sh`, translate schema/OPA/referential/HCL/plan-firewall errors into plain language, and guide maintainers to a compliant fix.
