---
name: review-terraform-plan
description: Coaches contributors of any IaC experience level through running a read-only OpenTofu plan (./scripts/tofu-plan.sh), interpreting + / ~ / - / import diff symbols, tracing changes back to YAML files in config/, and safely aligning drift. Use this skill when a user asks to run, inspect, or understand a Terraform/OpenTofu plan.
---

# Reviewing & Aligning an OpenTofu Plan (`GHEC-IaC`)

Use this skill to guide users through reading `tofu plan` output clearly and building confidence with Infrastructure-as-Code.

---

## 1. Running a Safe Read-Only Plan

Always use the repository's read-only wrapper script (never raw `tofu apply` during alignment):

```bash
./scripts/tofu-plan.sh <org-slug>
# Or for the enterprise baseline stack:
./scripts/tofu-plan.sh enterprise
```

The wrapper runs `./scripts/validate.sh` first, uses an in-memory `GITHUB_TOKEN` (falling back to `gh auth token`), initializes the stack, and forwards any extra flags (such as `-target=module.teams`) to `tofu plan` without modifying GitHub.

---

## 2. How to Explain Plan Symbols to Contributors

Translate OpenTofu plan symbols into plain English:
- **`+ create`**: A new GitHub resource (for example, a new Repository Ruleset, `platform-admins` team, or Deployment Environment) that exists in YAML but not yet in GitHub.
- **`~ update in-place`**: An existing GitHub resource (adopted via `imports.tf`) whose live setting differs from YAML — e.g., upgrading `min_reviewers` from `0` to `2` or downgrading a team permission from `admin` to `maintain`.
- **`-/+ destroy and then create replacement`**: A destructive replacement. **Flag this prominently** — `prevent_destroy = true` and `[PLAN-SAFE-001]` block replacements on repositories, teams, memberships, and org/enterprise settings.
- **`- destroy`**: Removing a resource. Because `github_repository`, `github_team`, and baseline settings enforce `lifecycle { prevent_destroy = true }` and `[PLAN-SAFE-001]` hard-blocks deletes, simply deleting a repository from YAML will **fail** planning! To retire a repository safely, keep it in YAML with **`archived: true`** (producing an in-place `~ update`); to detach a resource from OpenTofu state without touching GitHub, pair YAML removal with an OpenTofu 1.8 `removed { from = ... lifecycle { destroy = false } }` block (`["forget"]`). (`archive_on_destroy = true` remains as a provider-level safety fallback.)
- **`import`**: Adopting an existing live GitHub resource into state via `environments/<org>/imports.tf` without recreating it.

---

## 3. Guiding Manual Alignment Back to YAML

When a user reviews a diff and wants to align the YAML config before applying:
1. Identify the exact resource address (e.g., `module.repositories.github_repository.this["my-repo"]`).
2. Trace it back to the owning YAML file:
   - Enterprise settings, FinOps ceilings & archetype baselines → `config/enterprise.yaml`
   - Org settings / Actions / OIDC / runner groups / budgets → `config/orgs/<org>/org.yaml`
   - Teams → `config/orgs/<org>/teams.yaml`
   - Repositories, Dependabot, rulesets, team access, environments, variables, Jira autolinks → `config/orgs/<org>/repos/<domain>.yaml`
3. Explain whether the difference is:
   - **Intentional Baseline Enforcement** (Tier 1/2 guardrail bringing a drifted repo up to standard — keep YAML as-is), or
   - **Legitimate Domain/Repo Tuning** (adjust a bounded Tier 2 dial in YAML within schema limits).
4. After any YAML edit, run `./scripts/validate.sh` (and `python3 scripts/generate_imports.py --org <org>` if existing live teams or repos were added/renamed), then re-run `./scripts/tofu-plan.sh <org>`.

---

## 4. Plan Safety Firewall & Targeted Wave Rollout (`validate_tfplan.py` & `cd-apply.yml`)

Every JSON plan (`tofu show -json`) is checked against [`policies/terraform_plan_guardrails.rego`](../../../policies/terraform_plan_guardrails.rego) and [`scripts/validate_tfplan.py`](../../../scripts/validate_tfplan.py):

- **`[PLAN-SAFE-001..003]` (Always Blocking)**: Blocks any `delete` or replace (`-/+`) of repositories, teams, memberships, or org/enterprise settings (`001`), blocks `platform-github` archival or disabling org Actions (`002`), and blocks Tier 1 public/admin violations (`003`). `removed { lifecycle { destroy = false } }` emits `["forget"]` and is permitted for safe state detachment.
- **`[PLAN-SAFE-004]` / `[PLAN-WARN-002]` (25-Resource Blast-Radius Ceiling)**:
  - Read-only PR runs (`ci-validate-plan.yml`, `--mode plan`) emit `[PLAN-WARN-002]` without failing the PR when mutations exceed `25`.
  - Live applies (`cd-apply.yml`, `--mode apply`) block when mutations exceed `25`.
- **Coaching Large / Initial Rollouts**: When a plan exceeds `25` mutating resources, guide Platform Admins to [`docs/apply-rollout-guide.md`](../../../docs/apply-rollout-guide.md) to execute [`cd-apply.yml`](../../../.github/workflows/cd-apply.yml) in **targeted `-target` waves** (`module.teams` → canary `platform-github` → `module.repositories.github_repository.this` → `module.org_baseline` → `github_repository_dependabot_security_updates.this` & `github_team_repository.this` → `github_repository_ruleset.default_branch` & full stack) once Phase 2 remote state and dry-run safety locks are unlocked.
