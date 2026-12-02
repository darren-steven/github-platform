# GitHub Enterprise Cloud UI Verification Guide (`portal-check.md`)

Use this post-apply checklist in **`https://github.com/enterprises/taswater`** and **`https://github.com/orgs/taswater/settings`** after executing Phase 2 OpenTofu waves and enabling REST reconciler mutations (see [`docs/apply-rollout-guide.md`](./apply-rollout-guide.md)) to visually verify all **Tier 1 (Locked Baselines)** and **Tier 2/3 (YAML Dials)**.

---

## 1. Enterprise Settings (`https://github.com/enterprises/taswater/settings`)

- **Authentication security (`settings/security`)**:
  - **SAML single sign-on**: Enforced via Entra ID (`security_settings.enforce_saml_sso: true` — asserted in YAML/OPA; managed out-of-band in IdP rather than mutated by OpenTofu).
- **Policies → Repositories**:
  - **Repository creation**: Public repository creation remains disabled in every managed organization (`members_can_create_public_repositories = false` enforced per organization via `modules/org-baseline/`).
- **Policies → Actions**:
  - **Repositories & allowed actions**: Enabled across organizations with `allowed_actions = "selected"`, allowing GitHub-owned and verified-creator actions (`github_enterprise_actions_permissions`).
  - **Workflow permissions**: Read-only default `GITHUB_TOKEN`, workflows cannot approve pull requests (`github_enterprise_actions_workflow_permissions`).
- **Code security and analysis**:
  - Secret scanning, push protection, and partner validity checks enabled for new repositories (`github_enterprise_security_analysis_settings`).
- **Billing & Cost Management → Budgets**:
  - Organization `actions` budget (`$500/mo`, `prevent_further_usage: true`, alerting `Donna.Hollis@taswater.com.au`) reconciled from `config/orgs/taswater/org.yaml` via `scripts/reconcile_rest_dials.py`.

---

## 2. Organization Settings (`https://github.com/orgs/taswater/settings`)

- **Member privileges (`settings/member_privileges`)**:
  - **Base permissions**: **`No permission` (`none`)** (`default_repository_permission = "none"`).
  - **Repository creation**: Public, Private, and Internal unmanaged creation all **Unchecked** (`org.yaml` → `security_dials`).
  - **Repository forking**: Allow forking of private and internal repositories **Unchecked**.
  - **Repository visibility change / deletion / issue deletion**: **Disabled** for members (Tier 1 REST baseline).
  - **Outside collaborators**: Allow repository administrators to invite outside collaborators **Unchecked**.
  - **Pages creation**: Public and Private Pages **Unchecked** (`members_can_create_public_pages = false` Tier 1).
- **Repository → Deploy keys**:
  - SSH deploy keys **Disabled** across organization repositories (`deploy_keys_enabled_for_repositories: false` via REST reconciler).
- **Code security and analysis (`settings/security_analysis`)**:
  - Dependency graph, Dependabot alerts, Dependabot security updates, GitHub Advanced Security, secret scanning, push protection, and validity checks enabled for new repositories.
- **Actions → General (`settings/actions`)**:
  - **Policies**: Selected repositories (`platform-github`, `platform-azuredevops`) + Allowed actions (`GitHub-owned`, `Verified creators`, `opentofu/setup-opentofu@*`) + **Require actions to be pinned to a full-length commit SHA** enabled.
  - **Workflow permissions**: Read repository contents and packages (`read`), **Allow GitHub Actions to create and approve pull requests** unchecked.
  - **Artifact and log retention**: `14` days (`actions_dials.artifact_retention_days`).
  - **OIDC subject claim**: Customized to `repo`, `context`, `job_workflow_ref` (`github_actions_organization_oidc_subject_claim_customization_template`).

---

## 3. Repository Rulesets, Tags & Environments (`https://github.com/TasWater/<repo>/settings`)

- **Rules → Rulesets (`settings/rules`)**:
  - **`default-branch-baseline`** (`Active`, targeting `~DEFAULT_BRANCH` — `main` on 26 repos, `master` on 125 legacy repos):
    - Blocks deletion and force-pushes; enforces `>= 2` approving reviews (`>= 3` + signed commits + linear history on `regulated-workload` repositories: `finance-mx-sapi-v1` in [`finance.yaml`](../config/orgs/taswater/repos/finance.yaml) and `test` in [`scada.yaml`](../config/orgs/taswater/repos/scada.yaml)), `dismiss_stale_reviews_on_push`, and `require_last_push_approval`.
  - **`release-tags-immutability`** (`Active`, targeting `refs/tags/v*` on all `149` non-sandbox repositories):
    - Blocks tag deletion (`deletion`), force-pushes (`non_fast_forward`), and tag retargeting (`update`).
- **Environments (`settings/environments`)**:
  - On **`platform-github`** ([`platform.yaml`](../config/orgs/taswater/repos/platform.yaml)): **`apply-taswater`** and **`apply-enterprise`** require `@taswater/platform-admins` approval with **Prevent self-review** enabled (`prevent_self_review = true`), administrator bypass disabled (`can_admins_bypass = false`), and protected-branch policy enabled.
  - On any repository that opts into a `prod`/`production`/`prd` environment: designated `approver_teams` review, `prevent_self_review = true`, and `can_admins_bypass = false` are enforced automatically.
