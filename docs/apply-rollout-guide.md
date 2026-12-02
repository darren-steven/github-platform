# Phase 2 Gated Apply & Targeted Wave Rollout Guide (`GHEC-IaC`)

This guide explains how to transition safely from read-only `tofu plan` alignment (Phase 1) to gated `tofu apply` execution (Phase 2), including **how to roll out large initial baselines in small, rate-limit-safe targeted waves**.

---

## 1. Defense-in-Depth Safety Nets

Every `tofu apply` is protected by four independent layers so an accidental YAML edit or misconfigured plan cannot delete repositories, wipe teams, or lock administrators out of the enterprise:

1. **Identity & Break-Glass Isolation**:
   - OpenTofu **never** manages Enterprise Owners, Organization Owners (`github_membership`), or Entra ID SAML SSO configuration. Maintain 2 break-glass Enterprise Owner accounts (with hardware FIDO2 MFA + SAML recovery codes) outside IaC and SCIM.
   - **Split GitHub Apps**: PR checks ([`ci-validate-plan.yml`](../.github/workflows/ci-validate-plan.yml)) use a **Read-Only Plan App** (`GH_APP_*`). Mutations in [`cd-apply.yml`](../.github/workflows/cd-apply.yml) use a separate **Environment-Scoped Apply App** (`GH_APPLY_APP_*`) that cannot remove org/enterprise owners.
2. **HCL Lifecycle Locks (`prevent_destroy = true` + `archive_on_destroy = true`)**:
   - Enforced in [`modules/domain-repositories/main.tf`](../modules/domain-repositories/main.tf), [`modules/teams/main.tf`](../modules/teams/main.tf), [`modules/org-baseline/main.tf`](../modules/org-baseline/main.tf), and [`modules/enterprise-baseline/main.tf`](../modules/enterprise-baseline/main.tf) (verified statically by [`scripts/validate_hcl.py`](../scripts/validate_hcl.py)).
3. **OPA / Python Plan-JSON Firewall ([`policies/terraform_plan_guardrails.rego`](../policies/terraform_plan_guardrails.rego) & [`scripts/validate_tfplan.py`](../scripts/validate_tfplan.py))**:
   - **`[PLAN-SAFE-001]`**: Hard-blocks any `delete` or destructive replacement (`-/+`) on repositories, teams, memberships, and org/enterprise settings.
   - **`[PLAN-SAFE-002]`**: Blocks control-plane self-lockout (setting `enabled_repositories = "none"` or archiving `platform-github`).
   - **`[PLAN-SAFE-003]`**: Verifies post-plan Tier 1 invariants (`visibility != "public"`, `archive_on_destroy != false`, `permission != "admin"`).
   - **`[PLAN-SAFE-004]`**: Caps single-apply mutations at **`25` resources** by default (`--mode apply` blocks; `--mode plan` on PRs emits `[PLAN-WARN-002]` in the job summary so Day-0 alignment PRs stay green).
4. **Two-Stage Saved-Plan Approval Gate ([`cd-apply.yml`](../.github/workflows/cd-apply.yml))**:
   - For OpenTofu stacks (`stack: taswater` or `stack: enterprise`), Stage 1 builds a binary `tfplan`, verifies remote state is enabled (blocks `backend "local"`), runs `validate_tfplan.py`, and records a `sha256sum` digest; Stage 2 requires `@taswater/platform-admins` approval (`prevent_self_review = true`) in the `apply-taswater` or `apply-enterprise` GitHub Environment and verifies `sha256sum -c tfplan.sha256` before applying.
   - For REST-only dials (`stack: taswater-rest-dials`), Stage 1 runs `reconcile_rest_dials.py --org taswater --check` as a read-only preview (no binary `tfplan` artifact), and Stage 2 runs the `apply-rest-dials` job behind the `apply-taswater` approval gate.

---

## 2. Prerequisites Before First Apply

1. **Enable Remote State (`azurerm` + OIDC)**:
   - Uncomment the `backend "azurerm"` block (and remove `backend "local"`) in [`environments/taswater/backend.tf`](../environments/taswater/backend.tf) and [`environments/enterprise/backend.tf`](../environments/enterprise/backend.tf).
   - Ensure Azure Blob **Versioning**, **Soft Delete**, and **State Locking** are enabled on the storage account.
2. **Configure Protected GitHub Environments on `platform-github`**:
   - Create `apply-taswater` and `apply-enterprise` with `@taswater/platform-admins` as required reviewers (`prevent_self_review` enabled, deployment branch restricted to `main`).
   - Add `GH_APPLY_APP_ID` and `GH_APPLY_APP_PRIVATE_KEY` as Environment secrets.
3. **Unlock Apply Workflow Variable**:
   - Set repository variable `TOFU_APPLY_ENABLED=true` on `platform-github`.
4. **Remove Dry-Run Safety Locks in Code (Final Cutover PR)**:
   - Currently, [`cd-apply.yml`](../.github/workflows/cd-apply.yml) keeps `#tofu apply -input=false -no-color "$RUNNER_TEMP/verified-plan/tfplan"` commented out in `apply-taswater` and `apply-enterprise` and prefixes `reconcile_rest_dials.py --org taswater --apply` with `echo`, while [`scripts/reconcile_rest_dials.py`](../scripts/reconcile_rest_dials.py) has all mutating `PATCH`/`PUT`/`POST`/`DELETE` calls commented out (`[DRY-RUN]`). Uncomment those mutation lines only when Steps 1–3 are verified.

---

## 3. Initial Rollout: Targeted Wave Approach (`-target`)

For `taswater` (**151 governed repositories** and **16 teams**), the initial Day-0 stack resolves **795 HCL resource instances** (`408` `import {}` blocks in [`environments/taswater/imports.tf`](../environments/taswater/imports.tf) + `387` net-new rulesets, team links, teams, and environments). Applying all of them in a single run would exceed the `25`-resource blast-radius ceiling (`[PLAN-SAFE-004]`) and risk tripping GitHub's secondary API rate limits (~80 mutating requests/minute).

Instead, run **Actions → GitHub IaC Gated OpenTofu Apply (`cd-apply.yml`)** from `main` across **5 controlled wave groups (10 workflow runs)** using the `target` workflow input. Note that `module.repositories.github_repository.this` **must** run before `module.org_baseline` because `module.org_baseline` consumes `module.repositories.repository_ids_by_name`:

| Wave | `stack` Input | `target` Input | `max_changes` | What It Does |
| :--- | :--- | :--- | :---: | :--- |
| **Wave 1: Teams** | `taswater` | `module.teams` | `25` | Imports 15 existing teams (`14` root + `1` child `j4rvis`) and creates `platform-admins` (`16` total, `privacy = "closed"`). Zero repository changes. |
| **Wave 2a: Control-Plane Canary** | `taswater` | `module.repositories.github_repository.this["platform-github"]` | `25` | Imports and aligns `platform-github` first as a single-repository canary. |
| **Wave 2b: All Repositories (Imported In-Place)** | `taswater` | `module.repositories.github_repository.this` | `200` | Imports all 151 repositories into state and aligns merge/security baselines in-place so `repository_ids_by_name` is populated. *(Or set `break_glass_bulk_wave: true` after reviewing Stage 1.)* |
| **Wave 2c: Org Baseline** | `taswater` | `module.org_baseline` | `25` | Imports org settings (`17115435`), Actions permissions (`platform-github` & `platform-azuredevops`), read-only workflow token defaults, and OIDC subject claim template. |
| **Wave 3a: Dependabot Security Updates** | `taswater` | `module.repositories.github_repository_dependabot_security_updates.this` | `200` | Imports and aligns Dependabot security updates across all 151 active repositories. |
| **Wave 3b: Team-to-Repo Access** | `taswater` | `module.repositories.github_team_repository.this` | `300` | Imports 87 existing team links and creates 82 least-privilege `pull`/`triage`/`push`/`maintain` bindings (`169` total). |
| **Wave 4a: Default Branch Rulesets** | `taswater` | `module.repositories.github_repository_ruleset.default_branch` | `200` | Creates `151` `~DEFAULT_BRANCH` Repository Rulesets (`min_reviewers >= 2`, stale review dismissal, last-push approval). |
| **Wave 4b: Release Tag Rulesets, Autolinks & Environments** | `taswater` | *(leave blank — full stack)* | `200` | Creates `149` `refs/tags/v*` tag rulesets, imports the `platform-github` Jira autolink (`PPLCTNS-`), reconciles the `3` configured deployment environments (`apply-taswater`, `apply-enterprise`, and `AzureNamingTool:Development` — import manually first if `Development` already exists), and verifies `0` remaining drift. |
| **Wave 5: Enterprise & REST Dials** | `enterprise`, then `taswater-rest-dials` | *(leave blank)* | `25` | Applies [`environments/enterprise/`](../environments/enterprise/README.md) baseline settings (import singleton enterprise resources first if pre-existing), then reconciles REST-only FinOps/security dials (`reconcile_rest_dials.py --apply`). |

> **Tip — Targeting a Single Repository Canary**:
> You can test all resources for one specific repository (e.g., a `sandbox` repo) before Wave 3/4 by passing its keyed resource address in `target`, such as:
> - `module.repositories.github_repository.this["sandbox-objects-scheduler"]`
> - `module.repositories.github_repository_ruleset.default_branch["sandbox-objects-scheduler"]`

Once Waves 1–5 are recorded in remote state, **steady-state Pull Request plans drop to `0–5` resources** and naturally stay well inside the default `max_changes = 25` ceiling without needing `-target` or `break_glass_bulk_wave`.

---

## 4. Safe Retirement & Detachment in Steady State

Because `prevent_destroy = true` and `[PLAN-SAFE-001]` block destructive deletes:

- **To freeze/retire a repository safely (recommended)**: Set `archived: true` on the repository entry in `config/orgs/<org>/repos/<domain>.yaml`. OpenTofu archives the repository in-place (read-only, stops active GHAS committer billing and scheduled Actions) without deleting code or history.
- **To stop managing a resource in OpenTofu without deleting it in GitHub**: Remove it from YAML **and** add an explicit OpenTofu 1.8 `removed` block in `environments/<org>/`:
  ```hcl
  removed {
    from = module.repositories.github_repository.this["example-repo"]
    lifecycle {
      destroy = false
    }
  }
  ```
  OpenTofu emits a non-destructive `["forget"]` state action, which passes `validate_tfplan.py` cleanly while leaving the live GitHub resource untouched.
