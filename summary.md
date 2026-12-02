# Executive & Operational Summary (`GHEC-IaC`)

This repository is the **GitHub Enterprise Cloud Infrastructure-as-Code (`GHEC-IaC`)** control plane for **TasWater** (`enterprise: taswater`, `organization: taswater`, numeric org ID `17115435`).

---

## 1. Current Estate & Snapshot Metrics

| Layer | Current State | Source of Truth |
| :--- | :--- | :--- |
| **Managed Enterprise & Orgs** | `1` enterprise (`taswater`), `1` governed organization (`taswater`) | [`config/enterprise.yaml`](./config/enterprise.yaml), [`config/orgs/taswater/org.yaml`](./config/orgs/taswater/org.yaml) |
| **GitHub Teams** | `16` governed teams (`15` live teams + net-new `platform-admins`; `1` child team `j4rvis` under `digital-delivery`) | [`config/orgs/taswater/teams.yaml`](./config/orgs/taswater/teams.yaml) |
| **Domain Repository Catalogs** | `24` domain files (`1–62` repos per file), `151` governed active repositories (`125` on `master`, `26` on `main`; `3` deployment environments; `1` Jira autolink) | [`config/orgs/taswater/repos/`](./config/orgs/taswater/README.md) |
| **Live Inventory Snapshot** | `15` teams and `155` repositories (`152` active including `FME_Support` + `3` archived: `FormsExpress`, `SSIS_FormsExpress_FileMover`, `api-work-orders-toapprove-v1`) | [`inventory/taswater.inventory.json`](./inventory/taswater.inventory.json) |
| **Initial Extraction Candidates** | `15` teams, `24` domain files, `151` repositories, and baseline drift log from initial extraction | [`candidates/taswater/drift-report.md`](./candidates/taswater/drift-report.md) |
| **OpenTofu Resources & Imports** | `795` HCL resource instances in `environments/taswater/` (`408` `import {}` blocks + `387` net-new rulesets, team bindings, teams, and environments) + `environments/enterprise/` | [`environments/taswater/`](./environments/taswater/README.md), [`environments/enterprise/`](./environments/enterprise/README.md) |

---

## 2. Three-Tier Governance Model ("Hardened Engine, Simple Dials")

1. **Tier 1 — Immutable Baselines**: Locked across [`schemas/`](./schemas/), [`policies/`](./policies/), [`modules/`](./modules/), and [`scripts/`](./scripts/) (`private`/`internal` visibility only, SAML SSO assertion, no team `admin` permissions, `min_reviewers >= 2` on `~DEFAULT_BRANCH`, `refs/tags/v*` immutability on non-sandbox archetypes, read-only `GITHUB_TOKEN`, non-sandbox GHAS, `prevent_destroy = true`, `archive_on_destroy = true`, and zero plain-text secrets).
2. **Tier 2 — Bounded Dials**: Safe, schema-validated YAML settings in `config/` (reviewer counts `2..5` or `3..5` for `regulated-workload`, merge strategies, repository features, Actions allowlists & `7..90` day artifact retention, runner groups, Copilot/Codespaces controls, and `$500/mo` Actions budget cap).
3. **Tier 3 — Self-Service Catalogs**: Maintainer-friendly team definitions (`teams.yaml`) and archetype-backed domain repository catalogs (`repos/<domain>.yaml`).

---

## 3. Rollout Readiness Status

- **Phase 1 (Active — Read-Only Alignment & Safety Verification)**:
  - `./scripts/validate.sh` enforces 4 validation stages offline (JSON Schema + cross-file + policy/FinOps checks, Conftest Rego, Python unit tests + static HCL guardrails, and cross-agent skill/SHA-pin/path/CODEOWNERS checks).
  - [`ci-validate-plan.yml`](./.github/workflows/ci-validate-plan.yml) runs read-only `tofu plan`, evaluates the OpenTofu Plan Safety Firewall ([`scripts/validate_tfplan.py`](./scripts/validate_tfplan.py)), and runs `scripts/reconcile_rest_dials.py --org taswater --check`.
- **Phase 2 (Staged — Safety-Locked Pending Cutover)**:
  - [`cd-apply.yml`](./.github/workflows/cd-apply.yml) and [`scripts/reconcile_rest_dials.py`](./scripts/reconcile_rest_dials.py) currently keep live mutations commented out / `echo`-prefixed (`[DRY-RUN]`) and `environments/*/backend.tf` uses `backend "local"` until Azure Blob OIDC remote state, protected GitHub Environments (`apply-taswater`, `apply-enterprise`), and wave rollout steps in [`docs/apply-rollout-guide.md`](./docs/apply-rollout-guide.md) are activated.
