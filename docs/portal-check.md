# GitHub Enterprise Cloud UI Verification Guide (`portal-check.md`)

Use this checklist in **`https://github.com/enterprises/taswater`** and **`https://github.com/orgs/taswater/settings`** to visually verify the **Tier 1 (Locked Baselines)** and **Tier 2/3 (YAML Dials)** enforced by OpenTofu and `scripts/reconcile_rest_dials.py`.

---

## 1. Enterprise Settings (`https://github.com/enterprises/taswater/settings`)

- **Authentication security (`settings/security`)**:
  - **SAML single sign-on**: Enforced via Entra ID (`security_settings.enforce_saml_sso: true`).
- **Policies → Repositories**:
  - **Repository creation**: Public repository creation blocked across all organizations (`members_can_create_public_repositories: false`).
- **Policies → Actions**:
  - **Workflow permissions**: Read-only default `GITHUB_TOKEN`, workflows cannot approve pull requests (`github_enterprise_actions_workflow_permissions`).
- **Code security and analysis**:
  - Secret scanning, push protection, and partner validity checks enabled for new repositories (`github_enterprise_security_analysis_settings`).
- **Billing & Cost Management → Budgets**:
  - Organization `actions` budget (`$500/mo`, `prevent_further_usage: true`) reconciled from `config/orgs/taswater/org.yaml`.

---

## 2. Organization Settings (`https://github.com/orgs/taswater/settings`)

- **Member privileges (`settings/member_privileges`)**:
  - **Repository creation**: Public, Private, and Internal unmanaged creation all **Unchecked** (`org.yaml` → `security_dials`).
  - **Repository forking**: Allow forking of private and internal repositories **Unchecked**.
  - **Repository visibility change / deletion / issue deletion**: **Disabled** for members (Tier 1 REST baseline).
  - **Outside collaborators**: Allow repository administrators to invite outside collaborators **Unchecked**.
  - **Pages creation**: Public and Private Pages **Unchecked** (`members_can_create_public_pages = false` Tier 1).
- **Actions → General (`settings/actions`)**:
  - **Policies**: Selected repositories (`platform-github`, `platform-azuredevops`) + Allowed actions (`GitHub-owned`, `Verified creators`, `opentofu/setup-opentofu@*`) + **Require actions to be pinned to a full-length commit SHA** enabled.
  - **Artifact and log retention**: `14` days (`actions_dials.artifact_retention_days`).
  - **OIDC subject claim**: Customized to `repo`, `context`, `job_workflow_ref` (`github_actions_organization_oidc_subject_claim_customization_template`).

---

## 3. Repository Rulesets, Tags & Environments (`https://github.com/TasWater/<repo>/settings`)

- **Rules → Rulesets (`settings/rules`)**:
  - **`default-branch-baseline`** (`Active`, targeting `~DEFAULT_BRANCH`):
    - Blocks deletion and force-pushes; enforces `>= 2` approving reviews (`>= 3` + signed commits on `scada` and `finance`), `dismiss_stale_reviews_on_push`, and `require_last_push_approval`.
  - **`release-tags-immutability`** (`Active`, targeting `refs/tags/v*`):
    - Blocks tag deletion, force-updates, and tag hijacking on all non-sandbox archetypes.
- **Environments (`settings/environments`)**:
  - **`prod`** environment requires designated `approver_teams` review with **Prevent self-review** enabled (`prevent_self_review = true`) and administrator bypass disabled (`can_admins_bypass = false`).
