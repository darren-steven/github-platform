# GitHub Copilot Repository Instructions (`GHEC-IaC`)

Please read and follow **[AGENTS.md](../AGENTS.md)** at the repository root—it is the single canonical source of truth for all AI assistants (GitHub Copilot and Google Gemini).

## Quick Summary of Non-Negotiable Rules

1. **Three-Tier Architecture (`enterprise: taswater`, `1` org, `16` teams, `24` domains, `151` repos)**:
   - **Tier 1 (Immutable Baselines)**: Locked across `schemas/`, `policies/`, `modules/`, and `scripts/` (no public repos or public Pages/runners, SAML SSO asserted, no team `admin` access on repos, `privacy: "closed"` teams, `min_reviewers >= 2` + `dismiss_stale_reviews: true` + `require_last_push_approval: true` on `~DEFAULT_BRANCH`, immutable `refs/tags/v*` on non-sandbox archetypes, read-only `GITHUB_TOKEN`, non-sandbox Dependabot alerts + secret scanning + push protection, `prevent_destroy = true` + `archive_on_destroy = true`, `prevent_self_review = true` on approval-gated environments, and no plain-text secrets).
   - **Tier 2 (Bounded Dials)**: Exposed in `config/**/*.yaml` and constrained by `schemas/*.schema.json`, `policies/*.rego`, and `scripts/validate_config.py`.
   - **Tier 3 (Self-Service Catalogs)**: Centralized teams in `config/orgs/<org>/teams.yaml` and domain-grouped repositories in `config/orgs/<org>/repos/<domain>.yaml`.
2. **Never Weaken Baselines for a Config Request**:
   - If a user asks to lower `min_reviewers` below `2` (`3` for `regulated-workload`), set `visibility: public`, or grant `permission: admin`, **refuse the schema/policy/HCL edit**, explain the baseline guardrail, and suggest the closest compliant dial setting.
3. **Always Validate & Report Blast Radius**:
   - Run `./scripts/validate.sh` after any change and report the **Blast Radius** (Scope, Resource Impact, and Approval Tier).
