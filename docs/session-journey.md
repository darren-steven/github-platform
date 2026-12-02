# From Live GitHub Estate to Governed `GHEC-IaC`: Architecture & Rollout Journey

This document captures the architectural evolution, governance design, live `taswater` extraction, and defense-in-depth rollout strategy of **`GHEC-IaC`**. It is structured so you can use it directly as a **presentation walkthrough or operator onboarding storyboard**.

---

## Presentation Story Arc (5-Slide Summary)

1. **The Challenge**: Governing ~150+ repositories and ~16 teams in **GitHub Enterprise Cloud (GHEC)** across maintainers of varying IaC experience fails if everyone edits raw OpenTofu HCL (risking weakened rulesets or accidental deletions) or if every routine repository change bottlenecks on Platform Admins.
2. **The Architecture ("Hardened Engine, Simple Dials")**:
   - **Tier 1 (Immutable Baselines)**: Locked across JSON Schemas ([`schemas/`](../schemas/)), OPA/Python policies ([`policies/`](../policies/), [`scripts/validate_config.py`](../scripts/validate_config.py)), OpenTofu HCL ([`modules/`](../modules/)), and the Plan Safety Firewall ([`scripts/validate_tfplan.py`](../scripts/validate_tfplan.py)).
   - **Tier 2 (Bounded Dials)**: Tunable security, Actions, OIDC, runner-group, and FinOps dials in IDE-validated YAML (`config/**/*.yaml`).
   - **Tier 3 (Self-Service Catalogs)**: Centralized teams ([`config/orgs/taswater/teams.yaml`](../config/orgs/taswater/teams.yaml)) and 24 domain-grouped repository catalogs ([`config/orgs/taswater/repos/`](../config/orgs/taswater/README.md)) inheriting from 4 archetypes (`standard-microservice`, `regulated-workload`, `shared-library`, `sandbox`).
3. **AI-First Guardrails (Google Gemini + GitHub Copilot Parity)**:
   - Unified instructions in [`AGENTS.md`](../AGENTS.md), [`GEMINI.md`](../GEMINI.md), [`.github/copilot-instructions.md`](../.github/copilot-instructions.md), and **6 canonical `SKILL.md` skills** in `.agents/skills/` ensure AI assistants adjust YAML dials within bounds and never weaken Tier 1 controls.
4. **Automated Live Extraction & Config-Driven Import Alignment (`taswater`)**:
   - Exported live GitHub inventory (`15` teams, `155` repositories including `3` archived, numeric org ID `17115435`) into [`inventory/taswater.inventory.json`](../inventory/taswater.inventory.json), auto-deduced `24` domain catalogs and remediations in [`candidates/taswater/drift-report.md`](../candidates/taswater/drift-report.md), and generated `408` OpenTofu 1.8 `import {}` blocks in [`environments/taswater/imports.tf`](../environments/taswater/imports.tf).
5. **Defense-in-Depth Safety Nets for Zero-Downtime Cutover**:
   - Combined `prevent_destroy = true` + `archive_on_destroy = true` in HCL, an OPA/Python Plan Firewall capping single applies at `<= 25` changes (`[PLAN-SAFE-001..004]`), SHA-pinned split GitHub App workflows, a REST FinOps reconciler ([`scripts/reconcile_rest_dials.py`](../scripts/reconcile_rest_dials.py)), and a 5-wave `-target` rollout plan ([`docs/apply-rollout-guide.md`](./apply-rollout-guide.md)).

---

## Step-by-Step Engineering Walkthrough

### Phase 1: Three-Tier Governance & Cross-Agent AI Guardrails

1. **Declarative Schema & Policy First**:
   - Authored [`schemas/enterprise.schema.json`](../schemas/enterprise.schema.json), [`schemas/org.schema.json`](../schemas/org.schema.json), [`schemas/teams.schema.json`](../schemas/teams.schema.json), and [`schemas/domain-repos.schema.json`](../schemas/domain-repos.schema.json) so VS Code / IDE users get inline schema validation via `# yaml-language-server: $schema=...`.
   - Paired schemas with OPA Rego policies ([`policies/enterprise_baseline.rego`](../policies/enterprise_baseline.rego), [`policies/org_baseline.rego`](../policies/org_baseline.rego), [`policies/repo_guardrails.rego`](../policies/repo_guardrails.rego)) and Python referential checks ([`scripts/validate_config.py`](../scripts/validate_config.py)) to enforce cross-file rules (`teams.yaml` ↔ `repos/*.yaml` ↔ `org.yaml` ↔ `enterprise.yaml`).
2. **Unified `SKILL.md` Catalog & Repo Hygiene Checks**:
   - Built 6 shared skills (`adjust-org-dial`, `author-github-module`, `create-baseline-dial`, `explain-policy-failure`, `onboard-project`, `review-terraform-plan`) and verified them automatically in Step `[4/4]` of [`scripts/validate.sh`](../scripts/validate.sh) via [`scripts/validate_agent_guardrails.py`](../scripts/validate_agent_guardrails.py) (which also enforces 40-char workflow Action SHA pins, lowercase Windows/macOS-safe paths, relative links, and valid `.github/CODEOWNERS` teams).

---

### Phase 2: Extracting & Remediating the Live `taswater` Organization

1. **Read-Only Inventory Snapshot**:
   - Used [`scripts/export_github_inventory.py`](../scripts/export_github_inventory.py) (and [`.github/workflows/export-inventory.yml`](../.github/workflows/export-inventory.yml)) to capture live `taswater` metadata, teams, permissions, default branches (`125` legacy `master` + `26` `main`), GHAS posture, environments, and Jira autolinks into [`inventory/taswater.inventory.json`](../inventory/taswater.inventory.json).
2. **Heuristic Domain Clustering & Drift Remediation**:
   - Ran [`scripts/generate_config_candidates.py`](../scripts/generate_config_candidates.py) to cluster active repositories into `24` domain YAML files (`api.yaml`, `digital-delivery.yaml`, `gentrack.yaml`, `platform.yaml`, `scada.yaml`, `general-services.yaml`, etc.) and produce [`candidates/taswater/drift-report.md`](../candidates/taswater/drift-report.md):
     - Standardized `secret` teams to `privacy: "closed"`.
     - Downgraded live team `admin` repository permissions to `maintain`.
     - Converted `3` legacy `public` repositories (`AzureNamingTool`, `cordova-plugin-inappbrowser`, `cszbarIOS11`) to `private`.
     - Assigned fallback maintainer team ownership where repositories had zero team permissions.
     - Upgraded unprotected branches to archetype ruleset floors (`min_reviewers >= 2`, or `>= 3` + signed commits on `regulated-workload` domains `finance` and `scada`).
   - Stripped synthetic boilerplate `defaults.environments` so GitHub Deployment Environments are managed only where actively used (`apply-taswater` and `apply-enterprise` on `platform-github`, plus `Development` on `AzureNamingTool`).

---

### Phase 3: Modular OpenTofu Engine & REST FinOps Bridge

1. **Pure-HCL Inheritance & Dedicated Enterprise/Org Stacks**:
   - Built [`modules/config-resolver/`](../modules/config-resolver/README.md) to merge YAML layers and feed [`modules/org-baseline/`](../modules/org-baseline/README.md), [`modules/teams/`](../modules/teams/README.md) (two-pass root → child nesting), and [`modules/domain-repositories/`](../modules/domain-repositories/README.md) (modern `github_repository_ruleset` for `~DEFAULT_BRANCH` and `refs/tags/v*`, Dependabot security updates, Jira autolinks, environments, and Actions variables) inside [`environments/taswater/`](../environments/taswater/README.md) (`795` resources).
   - Isolated enterprise-level settings in [`environments/enterprise/`](../environments/enterprise/README.md) (`modules/enterprise-baseline/`).
   - Generated `408` native OpenTofu 1.8 `import {}` blocks via [`scripts/generate_imports.py`](../scripts/generate_imports.py) (including numeric org ID `17115435` for `github_organization_settings`) so `./scripts/tofu-plan.sh taswater` previews exact in-place alignment.
2. **Bridging Provider Gaps & FinOps Ceilings (`reconcile_rest_dials.py`)**:
   - Implemented [`scripts/reconcile_rest_dials.py`](../scripts/reconcile_rest_dials.py) to audit (`--check`) and preview/reconcile (`--apply`, currently safety-locked as `[DRY-RUN]`) settings not exposed in `integrations/github` (`6.13.0`), including Enhanced Billing budgets (`$500/mo` Actions cap), Actions artifact retention (`14` days), outside-collaborator & SSH deploy-key locks, Copilot idle-seat reclamation, Codespaces access policy, CodeQL default setup, missing `CODEOWNERS` files, and read-only Entra ID `idp_group_id` checks.

---

### Phase 4: Plan Safety Firewall & Staged Wave Rollout

1. **Pre-Apply Plan Firewall**:
   - Added [`policies/terraform_plan_guardrails.rego`](../policies/terraform_plan_guardrails.rego) and [`scripts/validate_tfplan.py`](../scripts/validate_tfplan.py) to block any `delete`/replace action on stateful resources (`[PLAN-SAFE-001]`), block control-plane lockout of `platform-github` (`[PLAN-SAFE-002]`), verify post-plan Tier 1 rules (`[PLAN-SAFE-003]`), and cap single-run blast radius at `25` changes (`[PLAN-SAFE-004]`).
2. **Two-Stage Saved-Plan CI/CD & Controlled Waves**:
   - Configured [`ci-validate-plan.yml`](../.github/workflows/ci-validate-plan.yml) for PR validation and [`cd-apply.yml`](../.github/workflows/cd-apply.yml) for `sha256sum`-verified, environment-gated wave rollouts (`Wave 1` teams → `Wave 2` canary, repos & org baseline → `Wave 3` Dependabot & team access → `Wave 4` branch/tag rulesets & environments → `Wave 5` enterprise & REST dials), keeping live mutation commands commented/echo-locked until final Phase 2 cutover.
