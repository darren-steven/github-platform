# GitHub App Credentials, Least Privilege & Privileged Apply Workflow

OpenTofu (`environments/enterprise/` and `environments/taswater/`) and `scripts/reconcile_rest_dials.py` authenticate to **GitHub Enterprise Cloud** using short-lived **GitHub App installation tokens** (in GitHub Actions) or scoped operator sessions—never long-lived Personal Access Tokens committed to configuration.

---

## 1. Separation of Plan/Audit vs. Privileged Apply

| Workflow Mode | Tools Executed | Required Token Permissions | When Used |
| :--- | :--- | :--- | :--- |
| **Validate & Plan (Standing Read-Only)** | `./scripts/validate.sh`, `tofu plan`, `scripts/reconcile_rest_dials.py --check`, `scripts/export_github_inventory.py` | **Read-only** on Enterprise Administration/Actions (`enterprise` stack), Organization Administration, Members/Teams, Billing/Copilot/Codespaces, and Repository Metadata, Administration, Contents (`CODEOWNERS`), Code Scanning, Actions, Variables, Dependabot, and Environments | Every pull request to `main` (`vars.TOFU_PLAN_ENABLED == 'true'`) and manual inventory exports. |
| **Apply (Gated Release / PIM-Elevated)** | `tofu apply`, `scripts/reconcile_rest_dials.py --apply` *(currently safety-locked in dry-run mode)* | **Read & Write** on Enterprise Administration/Actions (`apply-enterprise`), Organization Administration, Members/Teams, Billing, and Repository Administration, Rulesets, Environments, Actions, Variables, Dependabot, and Code Scanning *(never Enterprise/Org Owner membership or SAML mutation)* | Post-merge `workflow_dispatch` on `main` gated by the **`apply-taswater`** or **`apply-enterprise`** GitHub Environments (`@taswater/platform-admins` review, `prevent_self_review = true`). |

---

## 2. Running Validation, Drift Audits & Plans Locally

### Offline Schema, Policy & Guardrail Check (Zero Credentials Needed)

```bash
./scripts/validate.sh
```

### Read-Only REST Drift & FinOps Posture Check

```bash
gh auth login --hostname github.com
python3 scripts/reconcile_rest_dials.py --org taswater --check
```

*(Optional flags: `--fail-on-drift` to exit non-zero on drift, `--json-out <path>` to export structured results, `--api-url <url>`, and `--quiet`.)*

### Read-Only OpenTofu Plan Alignment

```bash
./scripts/tofu-plan.sh taswater
./scripts/tofu-plan.sh enterprise
```

*(Extra OpenTofu flags are forwarded, e.g., `./scripts/tofu-plan.sh taswater -target=module.teams`.)*

---

## 3. Production Remote State & Lockfile Hygiene

1. **Provider Checksums**: `.terraform.lock.hcl` files in `environments/enterprise/` and `environments/taswater/` are tracked in Git (locking `integrations/github` `6.13.0`) so CI verifies cryptographic provider hashes on every `tofu init`.
2. **State Backend**: Before enabling `tofu apply` in Phase 2, switch `environments/*/backend.tf` from the Phase 1 `backend "local"` block to Azure Blob Storage (`azurerm`) using Entra ID OIDC (`use_azuread_auth = true`, `use_oidc = true`) and remove the dry-run safety locks documented in [`docs/apply-rollout-guide.md`](./apply-rollout-guide.md).
3. **Never Commit Plans or State**: `*.tfstate*` and `tfplan` artifacts contain sensitive resource metadata and remain blocked by `.gitignore`.
