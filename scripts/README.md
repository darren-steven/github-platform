# Validation, Extraction, Reconciler & OpenTofu Helper Scripts (`scripts/`)

This directory contains the offline 4-stage validation harness, GitHub REST API inventory exporter, domain candidate generator, OpenTofu import generator, Plan Safety Firewall, REST-only FinOps/security reconciler, and unit test suites.

## Script Catalog

| Script | Purpose | Typical Invocation & Key Flags |
| :--- | :--- | :--- |
| [`validate.sh`](./validate.sh) | Unified 4-stage validation suite (`validate_config.py`, optional `conftest`, unit tests + `validate_hcl.py`, and `validate_agent_guardrails.py`). | `./scripts/validate.sh` |
| [`validate_config.py`](./validate_config.py) | Validates `config/enterprise.yaml` and `config/orgs/**` against `schemas/*.schema.json`, cross-file referential integrity, and security/FinOps policies. | Called by `validate.sh` |
| [`validate_hcl.py`](./validate_hcl.py) | Enforces Tier 1 HCL invariants (`prevent_destroy`, `archive_on_destroy`, `prevent_self_review`, no public repos/Pages/runners, no team `admin`), required `README.md`/`AGENTS.md` files, and advisory `tofu fmt -check` warnings. | Called by `validate.sh` |
| [`validate_agent_guardrails.py`](./validate_agent_guardrails.py) | Verifies `.agents/skills/*/SKILL.md` frontmatter, required guardrail docs, no legacy `.prompt.md` or machine-local paths, lowercase Windows/macOS-safe slugs (`PATH-CASE-COLLISION`), 40-char workflow SHA pins (`WORKFLOW-SHA-PIN`), and `.github/CODEOWNERS` teams (`CODEOWNERS-TEAM`). | Called by `validate.sh` |
| [`export_github_inventory.py`](./export_github_inventory.py) | Read-only GitHub REST API exporter writing `inventory/<org>.inventory.json` with timestamped stderr progress. | `python3 scripts/export_github_inventory.py --org taswater [--output <path>] [--api-url <url>] [--quiet]` |
| [`generate_config_candidates.py`](./generate_config_candidates.py) | Deduces domain-grouped YAML files (`candidates/<org>/repos/*.yaml`), `org.yaml`, `teams.yaml`, and `drift-report.md` from an inventory JSON snapshot. | `python3 scripts/generate_config_candidates.py --inventory inventory/taswater.inventory.json [--output-dir <dir>] [--include-archived]` |
| [`generate_imports.py`](./generate_imports.py) | Generates OpenTofu 1.8 `import {}` blocks (`environments/<org>/imports.tf`) for org settings (using numeric `organization.id`), Actions permissions, teams, repos, Dependabot security updates, team access, and Jira autolinks. | `python3 scripts/generate_imports.py --org taswater` |
| [`reconcile_rest_dials.py`](./reconcile_rest_dials.py) | Audits (`--check`) or previews (`--apply`, currently safety-locked in `[DRY-RUN]` mode with mutating HTTP calls commented out) REST-only dials: org locks, outside collaborators, deploy keys, validity checks, artifact retention, Enhanced Billing budgets, Copilot idle seats, Codespaces access policy, CodeQL default setup, missing `CODEOWNERS` (`REPO-CODEOWNERS-MISSING`), and root-team `idp_group_id` checks. | `python3 scripts/reconcile_rest_dials.py --org taswater --check [--fail-on-drift] [--json-out <path>] [--api-url <url>] [--quiet]` |
| [`tofu-plan.sh`](./tofu-plan.sh) | Safe read-only local wrapper (`validate.sh` → `tofu init` → `tofu plan`) for `<org-slug>` or `enterprise` (auto-falls back to `gh auth token` and forwards extra `tofu plan` flags). | `./scripts/tofu-plan.sh taswater [-target=module.teams]` |
| [`validate_tfplan.py`](./validate_tfplan.py) | Evaluates `tofu show -json` plan files against [`policies/terraform_plan_guardrails.rego`](../policies/terraform_plan_guardrails.rego) (`PLAN-SAFE-001..004`, `PLAN-WARN-001..002`). | `python3 scripts/validate_tfplan.py tfplan.json [--mode {plan,apply}] [--max-changes 25] [--allow-break-glass-override] [--summary-markdown <path>]` |
| [`test_inventory_and_candidates.py`](./test_inventory_and_candidates.py) | Offline regression suite covering inventory schema, domain deduction, numeric org ID imports, Jira autolinks, progress logging, and path case-collision detection. | Called by `validate.sh` |
| [`test_reconcile_rest_dials.py`](./test_reconcile_rest_dials.py) | Offline unit test suite verifying `--check` drift detection, `--apply` dry-run safety locks (`zero` live HTTP mutations while commented out), archived-repo skipping, and metadata-only `idp_group_id` checks. | Called by `validate.sh` |
| [`test_validate_tfplan.py`](./test_validate_tfplan.py) | Offline unit test suite verifying zero-destroy/zero-replace blocking, `platform-github` self-lockout checks, Tier 1 post-plan checks, and blast-radius ceilings. | Called by `validate.sh` |

## Cross-Platform Path Rule (Windows / macOS / Linux)

Always use **lowercase** slugs (`taswater`) for paths on disk. Even if a GitHub Organization's display login is `TasWater`, all CLI scripts normalize `--org` to lowercase and `validate_agent_guardrails.py` rejects mixed-case paths (`[PATH-UPPERCASE-SLUG]` / `[PATH-CASE-COLLISION]`).
