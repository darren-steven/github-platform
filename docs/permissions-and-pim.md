# GitHub App Credentials, Least Privilege & Privileged Apply Workflow

OpenTofu (`environments/enterprise/` and `environments/taswater/`) and `scripts/reconcile_rest_dials.py` authenticate to **GitHub Enterprise Cloud** using short-lived **GitHub App installation tokens** (in GitHub Actions) or scoped operator sessions—never long-lived Personal Access Tokens committed to configuration.

---

## 1. Separation of Plan/Audit vs. Privileged Apply

| Workflow Mode | Tools Executed | Required Token Permissions | When Used |
| :--- | :--- | :--- | :--- |
| **Validate & Plan (Standing Read-Only)** | `./scripts/validate.sh`, `tofu plan`, `scripts/reconcile_rest_dials.py --check`, `scripts/export_github_inventory.py` | **Read-only** on Organization Administration, Members/Teams, Repository Administration, Actions, Environments, and Billing | Every pull request to `main` and scheduled drift/inventory exports. |
| **Apply (Gated Release / PIM-Elevated)** | `tofu apply`, `scripts/reconcile_rest_dials.py --apply` | **Read & Write** on Organization Administration, Members/Teams, Repository Administration, Rulesets, Environments, Actions, and Billing | Post-merge production release gated by the `prod` GitHub Environment (`prevent_self_review = true`) or approved Entra ID PIM elevation. |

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

### Read-Only OpenTofu Plan Alignment

```bash
./scripts/tofu-plan.sh taswater
```

---

## 3. Production Remote State & Lockfile Hygiene

1. **Provider Checksums**: `.terraform.lock.hcl` files in `environments/enterprise/` and `environments/taswater/` are tracked in Git so CI verifies `integrations/github` cryptographic hashes on every `tofu init`.
2. **State Backend**: Before running `tofu apply` in Phase 2, switch `environments/*/backend.tf` from the Phase 1 local state block to the Azure Blob Storage (`azurerm`) backend using Entra ID OIDC (`use_azuread_auth = true`, `use_oidc = true`).
3. **Never Commit Plans or State**: `*.tfstate*` and `tfplan` artifacts contain sensitive resource metadata and remain blocked by `.gitignore`.
