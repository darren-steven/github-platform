# Extracting Existing GitHub Enterprise Config & Generating Candidates

This guide explains how to extract the current state of an existing **GitHub Enterprise Cloud** organization (such as `taswater`: `15` live teams and `155` repositories — `152` active + `3` archived), automatically deduce **domain-grouped YAML files** (`config/orgs/<org>/repos/<domain>.yaml`), and review a **Governance Drift Report** before promoting changes into `config/`.

---

## Overview of the Extraction & Candidate Pipeline

1. **Step 1 — Read-Only Inventory Snapshot (`scripts/export_github_inventory.py`)**:
   - Queries the GitHub REST API using a read-only token (`GITHUB_TOKEN`, `GH_TOKEN`, or `gh auth token`; customizable via `--api-url` or `GITHUB_API_URL`).
   - Exports organization settings (including numeric `organization.id`, `outside_collaborators_count`, and `artifact_retention_days`), teams (including hierarchy and Entra ID group mappings), and all repositories (including team permissions, default-branch protection, GHAS settings, deployment environments, and repository `autolinks`) to `inventory/<org>.inventory.json` (validated against [`schemas/organization-inventory.schema.json`](../schemas/organization-inventory.schema.json)).
2. **Step 2 — Domain Deduction & Candidate YAML Generation (`scripts/generate_config_candidates.py`)**:
   - Reads `inventory/<org>.inventory.json` offline and generates schema-compliant YAML candidates in `candidates/<org>/` (customizable via `--output-dir`):
     - `candidates/<org>/org.yaml`
     - `candidates/<org>/teams.yaml`
     - `candidates/<org>/repos/<domain>.yaml`
     - `candidates/<org>/drift-report.md`
3. **Step 3 — Review, Register & Promote by Domain**:
   - Inspect `candidates/<org>/drift-report.md` with domain maintainers, register `<org>` in `config/enterprise.yaml` (`managed_organizations`), promote reviewed `org.yaml`, `teams.yaml`, and `repos/<domain>.yaml` files into `config/orgs/<org>/`, regenerate `environments/<org>/imports.tf` via `scripts/generate_imports.py --org <org>`, and run `./scripts/validate.sh`.

---

## How Domain Alignment Is Deduced Automatically

When `scripts/generate_config_candidates.py` processes active repositories in an organization, it groups them into `repos/<domain>.yaml` files (`24` domain files for `taswater`) using three signals in priority order:

1. **Team Associations (Primary Signal)**:
   - Inspects non-cross-cutting teams granted `push`, `maintain`, or `admin` access on a repository (ignoring org-wide teams matching `platform-admins`, `security-auditors`, `auditors`, or `org-admins`).
   - Strips role suffixes (`-maintainers`, `-developers`, `-contributors`, `-engineers`, `-leads`, `-admins`, `-readers`, `-team`) to identify the owning domain stem.
   - *Example*: Repositories assigned to `digital-delivery` or `operations-team` are automatically grouped into `repos/digital-delivery.yaml` (`17` repos) and `repos/operations.yaml` (`2` repos).
2. **Multi-Repository Name Prefixes (Secondary Signal)**:
   - If a repository has no domain-specific team assigned yet, the generator checks for 1- or 2-token hyphenated prefixes shared by 2 or more repositories in the organization.
   - *Example*: `api-*` (`5` repos) and `customer-interaction-*` (`2` repos) are grouped into `repos/api.yaml` and `repos/customer-interaction.yaml`.
3. **Repository Topics & Fallback (Tertiary Signal)**:
   - Falls back to the primary repository topic (e.g., `repos/powershell.yaml`), or places standalone uncategorized repositories into `repos/general-services.yaml`.

Within each deduced domain file, the generator computes the **most common `archetype` and `team_access` matrix** across the domain's repositories and hoists them into the top-level `defaults:` block (`environments` are only emitted per repository when live GitHub Deployment Environments exist).

---

## Commands to Run (GitHub Actions or Local CLI)

> **Cross-Platform Case-Sensitivity Note (Windows / macOS / Linux)**: Always keep file and directory names **lowercase** (e.g. `taswater`, never `TasWater`). Even when GitHub's display login uses mixed case (`TasWater`), our scripts and manual workflow normalize slugs to lowercase automatically, and `./scripts/validate.sh` blocks case-colliding paths (`[PATH-CASE-COLLISION]` / `[PATH-UPPERCASE-SLUG]`) so checkouts never break on Windows.

### Option A — Run via GitHub Actions Manual Workflow (Recommended)

1. Open the **Actions** tab in GitHub and select **Export GitHub Org Inventory** ([`.github/workflows/export-inventory.yml`](../.github/workflows/export-inventory.yml)).
2. Click **Run workflow** on your branch with:
   - **`org`**: `taswater`
   - **`update_imports`**: `true` (regenerates `environments/taswater/imports.tf` across org settings, teams, repos, Dependabot security updates, team access, and Jira autolinks)
   - **`update_candidates`**: `false` (or `true` if refreshing `candidates/taswater/`)
   - **`commit_to_branch`**: `true` to commit the refreshed `inventory/taswater.inventory.json`, `environments/taswater/imports.tf`, and (when `update_candidates: true`) `candidates/taswater/` directly to your branch. Regardless of `commit_to_branch`, the workflow uploads the `github-inventory-<org>` artifact (`14`-day retention).

### Option B — Export Live Organization Inventory Locally (Read-Only)

Authenticate with `gh auth login` (or export a read-only `GITHUB_TOKEN` with `read:org` plus Repository `Metadata: Read`, `Administration: Read`, and `Environments: Read`), then run:

```bash
python3 scripts/export_github_inventory.py --org taswater
python3 scripts/generate_imports.py --org taswater
```

`export_github_inventory.py` accepts optional `--output <path>`, `--api-url <url>`, and `--quiet` flags, streaming timestamped `[team i/N]` and `[repo i/N]` progress lines to `stderr` by default.

### 2. Generate Candidate YAML Files & Drift Reports

Run the candidate generator against the exported snapshot:

```bash
python3 scripts/generate_config_candidates.py --inventory inventory/taswater.inventory.json
```

*(Optional flags: `--output-dir candidates/taswater` to customize the destination, and `--include-archived` to include `archived: true` repositories in generated domain YAML files instead of listing them as skipped.)*

> **Snapshot Provenance Note (`taswater`)**: [`candidates/taswater/`](../candidates/taswater/drift-report.md) reflects the initial onboarding extraction (`151` active + `3` archived = `154` repos), whereas [`inventory/taswater.inventory.json`](../inventory/taswater.inventory.json) was refreshed on `2026-11-25` (`152` active + `3` archived = `155` repos, adding `FME_Support` and numeric org ID `17115435`). Re-running `generate_config_candidates.py` refreshes `candidates/taswater/` with current schema blocks, optional-only environments, and `FME_Support`.

### 3. Review the Drift Report & Promote into `config/`

1. Open `candidates/<org>/drift-report.md` to review:
   - Deduced domain files and how each domain was inferred.
   - Archived repositories excluded from active onboarding.
   - **Baseline Drift Remediations**, including:
     - **Team Privacy Standardized**: Secret teams standardized to `privacy: "closed"`.
     - **Missing Team Access Assigned**: Unowned repositories assigned a fallback maintainer team (`maintain`).
     - **Team Admin Permission Downgraded**: Teams with live `admin` permission converted to `maintain` to satisfy Tier 1.
     - **Public Visibility Blocked (Tier 1)**: Public repositories set to `private` in candidate YAML.
     - **Branch Protection Upgraded**: Unprotected branches or `min_reviewers < 2` upgraded to archetype floors (`2`, or `3` for `regulated-workload`).
     - **Non-Standard Default Branch**: Legacy repositories using `master` flagged (while preserving `default_branch: master` in candidate YAML).
     - **Production Environment Gate Added** & **Environment Approver Team Assigned**: Any `prod`/`production`/`prd` environment missing `require_approval: true` or valid `approver_teams`.
2. Ensure `<org>` is listed in `config/enterprise.yaml` (`managed_organizations`), copy the reviewed `org.yaml`, `teams.yaml`, and `repos/<domain>.yaml` files into `config/orgs/<org>/`, regenerate `imports.tf`, and validate:
   ```bash
   python3 scripts/generate_imports.py --org taswater
   ./scripts/validate.sh
   ```
