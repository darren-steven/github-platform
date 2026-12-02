---
name: explain-policy-failure
description: >-
  Runs the validation suite (./scripts/validate.sh), parses JSON Schema, cross-file
  referential, OPA/Python policy, HCL, guardrail, or plan-firewall errors, explains in
  plain English why the guardrail blocked the change, and offers compliant remediation
  options. Use this skill when validation fails or when a maintainer asks why their
  change was rejected.
---

# Explain & Remediate Policy or Validation Failures (`explain-policy-failure`)

Use this skill whenever `./scripts/validate.sh` or a CI check fails, or when a maintainer is unsure why an edit was rejected.

## Workflow Steps

### Step 1: Execute Validation & Capture Output
Run the unified validation script:
```bash
./scripts/validate.sh
```

### Step 2: Classify the Failure Source
Identify which validation stage caught the issue:
1. **Stage `[1/4]` & `[2/4]` — Schema, Referential Integrity & Policy/FinOps Engine (`scripts/validate_config.py` & `policies/*.rego`)**:
   - **JSON Schema**: Syntax errors, unknown YAML keys, wrong types, disallowed `visibility: public` / `permission: admin`, or out-of-range numbers (`minimum` / `maximum` / `enum`).
   - **Cross-File Integrity**: Unknown team slugs (`[REPO-TEAM-REF]`, `[TEAMS-UNKNOWN-PARENT]`, `[ORG-FINOPS-003]`), duplicate repo names (`[REPO-DUPLICATE]`), unknown repo names in `org.yaml` (`[ORG-ACTIONS-004]`, `[ORG-RUNNER-003]`), disabling Actions on `platform-github` (`[ORG-ACTIONS-005]`), or org/filename mismatches.
   - **Governance & FinOps Policies**: `regulated-workload` below 3 reviewers or unsigned commits / unprotected release tags (`[REPO-POLICY-001/008]`), disabling `secret_scanning` / `push_protection` / `dependabot_alerts` on a non-sandbox archetype (`[REPO-POLICY-003]`), missing approval gates on `prod`/`production`/`prd` environments (`[REPO-POLICY-004/005]`), secret-like keys in `environment_variables` (`[REPO-POLICY-007]`), Jira autolink errors (`[REPO-JIRA-001..002]`), or FinOps budget/retention violations (`[ORG-FINOPS-001..009]`, `[REPO-FINOPS-001]`).
2. **Stage `[3/4]` — Unit Tests & Static HCL Guardrails (`scripts/validate_hcl.py`)**:
   - Triggered by Tier 1 HCL violations, missing `prevent_destroy = true` / `archive_on_destroy = true` / `prevent_self_review`, or missing `README.md` / `AGENTS.md` files in `modules/` and `environments/`.
3. **Stage `[4/4]` — Skills, Path Casing, SHA Pinning & CODEOWNERS (`scripts/validate_agent_guardrails.py`)**:
   - Triggered by uppercase slugs or Windows/macOS path case collisions (`[PATH-UPPERCASE-SLUG]`, `[PATH-CASE-COLLISION]`), unpinned workflow Actions (`[WORKFLOW-SHA-PIN]`), unknown `.github/CODEOWNERS` teams (`[CODEOWNERS-TEAM]`), hardcoded local machine paths, or invalid `SKILL.md` frontmatter.
4. **CI Plan Safety Firewall (`scripts/validate_tfplan.py` & `policies/terraform_plan_guardrails.rego`)**:
   - Triggered on `tofu show -json` plans by destructive deletes/replacements (`[PLAN-SAFE-001]`), control-plane lockout (`[PLAN-SAFE-002]`), post-plan Tier 1 regressions (`[PLAN-SAFE-003]`), or exceeding `25` mutating resources (`[PLAN-SAFE-004]`).

### Step 3: Translate into Plain Language for the Maintainer
Format your explanation clearly:
1. **What Failed**: File path, error code (e.g. `[REPO-POLICY-003]` or `[REPO-TEAM-REF]`), and YAML/HCL field.
2. **Why It Was Blocked**: The specific security, FinOps, or governance reason behind the guardrail (reference [docs/dials-catalog.md](../../../docs/dials-catalog.md)).
3. **How to Fix It Safely**: Provide the exact compliant snippet within allowed bounds.
   - *Reminder*: Never suggest editing `schemas/`, `policies/`, `modules/`, or `scripts/` to silence a validation error on a routine `config/` change.
