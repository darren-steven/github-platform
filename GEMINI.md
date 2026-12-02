# Gemini / Antigravity Workspace Rules

# AI Agent Guardrails & Operating Rules (`GHEC-IaC`)

Welcome to the **GitHub Enterprise Cloud Infrastructure-as-Code (`GHEC-IaC`)** repository.
This file (`GEMINI.md`) summarizes [`AGENTS.md`](AGENTS.md), which is the full canonical source of truth for AI assistants operating in this repository.

---

## 1. Core Architectural Philosophy: "Hardened Engine, Simple Dials"

This repository governs **GitHub Enterprise Cloud (GHEC)** (`enterprise: taswater`; `1` managed organization `taswater`, `16` teams, `24` domain files, and `151` repositories, extensible via `config/orgs/<org>/`) using a declarative **YAML Configuration Layer** (`config/`) validated by **JSON Schemas** (`schemas/`), **OPA/Python Policy Guardrails** (`policies/`, `scripts/`), **OpenTofu HCL** (`modules/`, `environments/`), and **REST FinOps/Security Reconciliation** (`scripts/reconcile_rest_dials.py`).

1. **Tier 1 — Immutable Baseline (Locked in `schemas/`, `policies/`, `modules/`, & `scripts/`)**:
   - No public repositories (`visibility` restricted to `private` or `internal`), SAML SSO asserted, no repository `admin` permission granted to teams in YAML, `privacy: "closed"` on teams, mandatory PR reviews on `~DEFAULT_BRANCH` (`min_reviewers >= 2`, supporting `main` or legacy `master`), `dismiss_stale_reviews: true`, `require_last_push_approval: true`, immutable `refs/tags/v*` tags on non-sandbox archetypes, read-only default `GITHUB_TOKEN`, `prevent_destroy = true` + `archive_on_destroy = true`, non-sandbox Dependabot alerts + secret scanning + push protection, `prevent_self_review = true` on approval-gated environments, and no plain-text secrets in environment variables.
2. **Tier 2 — Bounded Dials (Exposed in `config/**/*.yaml`, Constrained by `schemas/` & `policies/`)**:
   - Safe configuration parameters tunable within approved boundaries (`min_reviewers` `2..5` or `3..5` for `regulated-workload`, merge strategies, repository feature toggles, `artifact_retention_days` `7..90`, `default_job_timeout_minutes` `15..180`, FinOps `copilot_dials` / `codespaces_dials` / `billing_budgets`, Jira autolinks, and status checks).
3. **Tier 3 — Self-Service Catalogs (`config/orgs/<org>/teams.yaml` & `config/orgs/<org>/repos/<domain>.yaml`)**:
   - Declarative onboarding of GitHub Teams (with hierarchy and audit-only Entra ID `idp_group_id` metadata) and domain-grouped repositories inheriting from enterprise archetypes (`standard-microservice`, `regulated-workload`, `shared-library`, `sandbox`).

---

## 2. Non-Negotiable AI Guardrails

1. **Never Weaken the Engine to Satisfy a Dial Request**:
   - Never modify `schemas/`, `policies/`, `modules/`, or `scripts/` to bypass a validation error or weaken a baseline bound unless explicitly performing a Platform Baseline Change.
2. **Zero Secrets & Zero Hardcoded Credentials**:
   - Never commit PATs, private keys, `*.tfstate`, or plain-text secrets in YAML/HCL.
3. **Explicit Blast-Radius Reporting**:
   - State **Scope** (single repo, domain group `1–62` repos, org-wide, or enterprise-wide), **Resource Impact**, and **Approval Requirement** (`Maintainer` for `repos/*.yaml` & `teams.yaml`; `Platform Admin` for `enterprise.yaml`, `org.yaml`, `modules/`, `environments/`, `schemas/`, `policies/`, `scripts/`, `.agents/`, `.github/`) before finalizing changes.
4. **Mandatory Verification Loop**:
   - Always run `./scripts/validate.sh` after editing configs, schemas, policies, modules, environments, scripts, skills, or workflows, and keep all markdown links inside repository files repository-relative.
