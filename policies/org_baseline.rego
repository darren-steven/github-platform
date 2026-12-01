package main

import rego.v1

# =============================================================================
# Organization Baseline Policies (`policies/org_baseline.rego`)
# Enforces cross-field invariants on `config/orgs/<org>/org.yaml`
# =============================================================================

# Guardrail 1: Default minimum reviewers must be between 2 and 5
deny contains msg if {
	input.organization
	count_val := input.repository_defaults.min_reviewers
	count_val < 2
	msg := sprintf(
		"[ORG-BASELINE-001] repository_defaults.min_reviewers is set to %d, which violates the Tier 1 four-eyes baseline (minimum allowed is 2).",
		[count_val],
	)
}

deny contains msg if {
	input.organization
	count_val := input.repository_defaults.min_reviewers
	count_val > 5
	msg := sprintf(
		"[ORG-BASELINE-002] repository_defaults.min_reviewers is set to %d, which exceeds the maximum bound of 5.",
		[count_val],
	)
}

# Guardrail 2: At least one merge strategy must be enabled in repository_defaults
deny contains msg if {
	input.organization
	merges := input.repository_defaults.allowed_merge_types
	not merges.squash
	not merges.merge_commit
	not merges.rebase
	msg := "[ORG-BASELINE-003] repository_defaults.allowed_merge_types must enable at least one merge strategy (squash, merge_commit, or rebase)."
}

# Guardrail 3: GitHub Actions job timeout must be within 15..180 minutes and token permissions read-only
deny contains msg if {
	input.organization
	timeout := input.actions_dials.default_job_timeout_minutes
	timeout < 15
	msg := sprintf(
		"[ORG-BASELINE-004] actions_dials.default_job_timeout_minutes (%d) cannot be less than 15 minutes.",
		[timeout],
	)
}

deny contains msg if {
	input.organization
	timeout := input.actions_dials.default_job_timeout_minutes
	timeout > 180
	msg := sprintf(
		"[ORG-BASELINE-005] actions_dials.default_job_timeout_minutes (%d) cannot exceed 180 minutes.",
		[timeout],
	)
}

deny contains msg if {
	input.organization
	input.actions_dials.default_workflow_permissions != "read"
	msg := "[ORG-BASELINE-006] actions_dials.default_workflow_permissions must be 'read' to enforce least privilege on GITHUB_TOKEN."
}

deny contains msg if {
	input.organization
	input.actions_dials.can_approve_pull_request_reviews != false
	msg := "[ORG-BASELINE-007] actions_dials.can_approve_pull_request_reviews must be false."
}

# Guardrail 4: Warn if runner groups are exposed to all repositories rather than selected
warn contains msg if {
	input.organization
	some rg in input.runner_groups
	rg.visibility == "all"
	msg := sprintf(
		"[ORG-BASELINE-WARN-001] Runner group '%s' has visibility='all'. Consider setting visibility='selected' for least privilege.",
		[rg.name],
	)
}

# Guardrail 5: Codespaces cannot be enabled without a hard-capped 'codespaces' billing budget
deny contains msg if {
	input.organization
	input.codespaces_dials.enabled == true
	not has_capped_codespaces_budget
	msg := "[ORG-FINOPS-001] codespaces_dials.enabled is true, so billing_budgets must include a 'codespaces' budget with prevent_further_usage: true."
}

has_capped_codespaces_budget if {
	some b in input.billing_budgets
	b.product_sku == "codespaces"
	b.prevent_further_usage == true
}

# Guardrail 6: Enabled Copilot must have an active seat_management mode and teams when assign_selected
deny contains msg if {
	input.organization
	input.copilot_dials.enabled == true
	input.copilot_dials.seat_management == "disabled"
	msg := "[ORG-FINOPS-002] copilot_dials.enabled is true, so copilot_dials.seat_management cannot be 'disabled'."
}

deny contains msg if {
	input.organization
	input.copilot_dials.enabled == true
	input.copilot_dials.seat_management == "assign_selected"
	count(input.copilot_dials.assigned_teams) == 0
	msg := "[ORG-FINOPS-002] copilot_dials.seat_management is 'assign_selected', so copilot_dials.assigned_teams must list at least one team slug."
}

# Guardrail 7: Enabled Codespaces with selected_members must list allowed_teams
deny contains msg if {
	input.organization
	input.codespaces_dials.enabled == true
	input.codespaces_dials.access_policy == "selected_members"
	count(input.codespaces_dials.allowed_teams) == 0
	msg := "[ORG-FINOPS-002] codespaces_dials.access_policy is 'selected_members', so codespaces_dials.allowed_teams must list at least one team slug."
}

# Guardrail 8: Selected Actions repositories must be explicitly named
deny contains msg if {
	input.organization
	input.actions_dials.enabled_repositories == "selected"
	count(input.actions_dials.enabled_repository_names) == 0
	msg := "[ORG-ACTIONS-001] actions_dials.enabled_repository_names must list at least one repository when enabled_repositories is 'selected'."
}

deny contains msg if {
	input.organization
	input.actions_dials.enabled_repositories != "selected"
	count(input.actions_dials.enabled_repository_names) > 0
	msg := "[ORG-ACTIONS-002] actions_dials.enabled_repository_names must be empty unless enabled_repositories is 'selected'."
}

deny contains msg if {
	input.organization
	names := input.actions_dials.enabled_repository_names
	unique_names := {name | some name in names}
	count(names) != count(unique_names)
	msg := "[ORG-ACTIONS-003] actions_dials.enabled_repository_names must not contain duplicate names."
}

# Guardrail 9: Reject duplicate product_sku entries in billing_budgets
deny contains msg if {
	input.organization
	skus := [b.product_sku | some b in input.billing_budgets]
	unique_skus := {s | some s in skus}
	count(skus) != count(unique_skus)
	msg := "[ORG-FINOPS-006] billing_budgets must not contain duplicate product_sku entries."
}

# Guardrail 10: Require an 'actions' budget whenever GitHub Actions is enabled
has_actions_budget if {
	some b in input.billing_budgets
	b.product_sku == "actions"
}

deny contains msg if {
	input.organization
	input.actions_dials.enabled_repositories != "none"
	not has_actions_budget
	msg := "[ORG-FINOPS-007] actions_dials.enabled_repositories is active, so billing_budgets must define an 'actions' spending cap."
}

# Guardrail 11: Block contradictory Codespaces state and warn on org-wide seat/compute allocation
deny contains msg if {
	input.organization
	input.codespaces_dials.enabled == true
	input.codespaces_dials.access_policy == "disabled"
	msg := "[ORG-FINOPS-008] codespaces_dials.enabled is true, so codespaces_dials.access_policy cannot be 'disabled'."
}

warn contains msg if {
	input.organization
	input.codespaces_dials.enabled == true
	input.codespaces_dials.access_policy == "all_members"
	msg := "[ORG-FINOPS-WARN-001] codespaces_dials.access_policy is 'all_members'. Prefer 'selected_members' to control compute spend."
}

warn contains msg if {
	input.organization
	input.copilot_dials.enabled == true
	input.copilot_dials.seat_management == "assign_all"
	msg := "[ORG-FINOPS-WARN-002] copilot_dials.seat_management is 'assign_all'. Prefer 'assign_selected' to control license spend."
}

# Guardrail 12: Runner groups with selected visibility or workflow restrictions must list targets
deny contains msg if {
	input.organization
	some rg in input.runner_groups
	rg.visibility == "selected"
	count(object.get(rg, "selected_repository_names", [])) == 0
	msg := sprintf(
		"[ORG-RUNNER-001] Runner group '%s' has visibility='selected' and must specify selected_repository_names.",
		[rg.name],
	)
}

deny contains msg if {
	input.organization
	some rg in input.runner_groups
	object.get(rg, "restricted_to_workflows", false) == true
	count(object.get(rg, "selected_workflows", [])) == 0
	msg := sprintf(
		"[ORG-RUNNER-002] Runner group '%s' sets restricted_to_workflows: true and must specify selected_workflows.",
		[rg.name],
	)
}
