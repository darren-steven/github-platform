# TasWater Organization Configuration (`config/orgs/taswater`)

This directory holds the active declarative GitHub Organization configuration for **`taswater`** (numeric GitHub org ID `17115435`), promoted and refined from [`candidates/taswater/`](../../../candidates/taswater/) for OpenTofu alignment and ongoing governance.

## Directory Layout & Current Metrics

| Path | Schema | Current Scope & Purpose |
| :--- | :--- | :--- |
| [`org.yaml`](./org.yaml) | [`schemas/org.schema.json`](../../../schemas/org.schema.json) | Organization-wide security dials (unmanaged repo creation/forking/outside collaborators disabled), Actions allowlists (`platform-github` & `platform-azuredevops`, SHA pinning, `14`d retention, OIDC claim lock), default branch baselines, runner groups, Copilot/Codespaces policies, and `$500/mo` Actions budget cap. |
| [`teams.yaml`](./teams.yaml) | [`schemas/teams.schema.json`](../../../schemas/teams.schema.json) | **16** GitHub Teams (`15` live teams + net-new `platform-admins`; `1` child team `j4rvis` under `digital-delivery`) with `privacy: "closed"` and optional audit-only Entra ID `idp_group_id` metadata. |
| `repos/<domain>.yaml` | [`schemas/domain-repos.schema.json`](../../../schemas/domain-repos.schema.json) | **24** domain files governing **151** active repositories (`85` `shared-library`, `62` `standard-microservice`, `2` `regulated-workload` in `finance.yaml` & `scada.yaml`, `2` `sandbox`; `125` preserving legacy `default_branch: master` and `26` on `main`; `3` deployment environments across `platform-github` and `AzureNamingTool`; `1` Jira autolink `PPLCTNS` on `platform-github`). |

> **Comparison with `candidates/taswater/` & `inventory/taswater.inventory.json`**:
> - `candidates/taswater/` reflects the initial baseline extraction (`15` teams, `24` domain files, `151` active repos + `3` skipped archived repos). Post-promotion refinements in `config/orgs/taswater/` added `platform-admins`, hardened `org.yaml` security/Actions/FinOps dials, upgraded `finance.yaml` and `scada.yaml` to `regulated-workload`, preserved `default_branch: master` on `125` legacy repos, configured `apply-taswater` / `apply-enterprise` environments and `PPLCTNS` Jira autolink on `platform-github`, and removed boilerplate `defaults.environments`.
> - `inventory/taswater.inventory.json` (refreshed `2026-11-25`) includes 1 newer active repository (`FME_Support`) in addition to the `151` governed repos and `3` archived repos (`FormsExpress`, `SSIS_FormsExpress_FileMover`, `api-work-orders-toapprove-v1`).

## Quick Workflow

1. Edit any YAML file here — VS Code provides real-time autocompletion and bound checks via `# yaml-language-server: $schema=...` and [`.vscode/settings.json`](../../../.vscode/settings.json).
2. Validate your changes locally:
   ```bash
   ./scripts/validate.sh
   ```
3. Preview live drift against GitHub without applying changes:
   ```bash
   ./scripts/tofu-plan.sh taswater
   ```
