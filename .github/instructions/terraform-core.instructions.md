---
applyTo: "modules/**/*.tf,environments/**/*.tf,policies/**/*.rego,schemas/**/*.json"
---

# Platform Engineering Rules for Core Engine & Guardrails

When assisting a user with files in `modules/`, `environments/`, `policies/`, or `schemas/`, follow the canonical rules in [modules/AGENTS.md](../../modules/AGENTS.md), [environments/AGENTS.md](../../environments/AGENTS.md), and the skills in [.agents/skills/author-github-module/SKILL.md](../../.agents/skills/author-github-module/SKILL.md) and [.agents/skills/create-baseline-dial/SKILL.md](../../.agents/skills/create-baseline-dial/SKILL.md):

1. **Protect Tier 1 GHEC Baselines**:
   - Never expose Tier 1 security invariants (`private`/`internal` repository visibility only, `archive_on_destroy = true`, `prevent_destroy = true`, no `admin` team permission, `github_repository_ruleset` protections on `~DEFAULT_BRANCH` and `refs/tags/v*`, `prevent_self_review = true` on approval-gated environments, `allows_public_repositories = false` on runner groups, and read-only default `GITHUB_TOKEN`) as toggles that weaken the baseline.
2. **Keep Typed Module Inputs & Tier 1 Validations**:
   - Keep YAML decoding and inheritance inside `modules/config-resolver/main.tf`, pass strongly typed composite objects into `modules/enterprise-baseline/`, `modules/org-baseline/`, `modules/teams/`, and `modules/domain-repositories/`, and retain `validation {}` blocks for Tier 1 security bounds.
3. **Synchronize Across Validation, Engine & Docs Layers**:
   - Any new or updated dial must be updated in lockstep across:
     1. `schemas/*.schema.json`
     2. `policies/*.rego` & `scripts/validate_config.py`
     3. `modules/*` & `environments/taswater/main.tf` / `environments/enterprise/main.tf` (or `scripts/reconcile_rest_dials.py` when REST-reconciled)
     4. `docs/dials-catalog.md` & `config/**/*.yaml`
4. **Use Stable String Keys with `for_each` for Collections**:
   - Always use `for_each` keyed by stable identifiers (repository name, team slug, runner group name) for collections of repositories, teams, rulesets, environments, and runner groups (`count` is reserved strictly for conditional singleton resources such as `github_actions_organization_oidc_subject_claim_customization_template`).
5. **Run Validation**:
   - Always execute `./scripts/validate.sh` before finishing.
