# AI Guardrails: OpenTofu Environments (`environments/`)

This file scopes AI assistant behavior when working inside `environments/`. It extends the root [`AGENTS.md`](../AGENTS.md).

## Non-Negotiable Rules for `environments/`

1. **Phase 1 Is Plan-Only; Phase 2 Uses Gated CI Apply Waves**:
   - Do **not** run local `tofu apply` or `tofu destroy`. Production applies run through [`.github/workflows/cd-apply.yml`](../.github/workflows/cd-apply.yml) after remote state is enabled, verified by [`scripts/validate_tfplan.py`](../scripts/validate_tfplan.py), and approved in `apply-taswater` / `apply-enterprise` (see [`docs/apply-rollout-guide.md`](../docs/apply-rollout-guide.md)).
   - Locally, always invoke `./scripts/tofu-plan.sh <org>` (which runs `./scripts/validate.sh` first) rather than raw `tofu` commands.
2. **Zero Secrets & Zero State Files in Git**:
   - Never commit `*.tfstate`, `*.tfstate.*`, `*.tfvars`, `tfplan`, or hardcoded GitHub tokens.
   - Authentication must use `GITHUB_TOKEN` injected in shell memory (e.g., via `gh auth token`).
3. **Keep `imports.tf` Synchronized**:
   - Regenerate `environments/<org>/imports.tf` via `python3 scripts/generate_imports.py --org <org>` whenever `teams.yaml` or `repos/*.yaml` changes during initial alignment.
4. **Coaching Contributors**:
   - When explaining `tofu plan` output to a user, follow [`.agents/skills/review-terraform-plan/SKILL.md`](../.agents/skills/review-terraform-plan/SKILL.md) to walk through `+` / `~` / `-` changes clearly and link every diff back to its YAML source file.
