package main

import rego.v1

# =============================================================================
# OpenTofu Plan Safety Firewall (`policies/terraform_plan_guardrails.rego`)
# Evaluates `tofu show -json <tfplan>` before `tofu apply` to enforce:
#   - [PLAN-SAFE-001] Zero-destroy / zero-replace on repos, teams, memberships,
#                     and org/enterprise baseline singletons
#   - [PLAN-SAFE-002] Control-plane self-lockout prevention (`platform-github`)
#   - [PLAN-SAFE-003] Post-plan Tier 1 security floor verification
#   - [PLAN-SAFE-004] Blast-radius mutation ceiling (default: 25 resources)
# =============================================================================

# Helper sets and functions
protected_no_delete_types := {
	"github_repository",
	"github_team",
	"github_team_membership",
	"github_membership",
	"github_organization_settings",
	"github_actions_organization_permissions",
	"github_actions_organization_workflow_permissions",
	"github_enterprise_actions_permissions",
	"github_enterprise_actions_workflow_permissions",
	"github_enterprise_security_analysis_settings",
}

mutating_addresses contains rc.address if {
	some rc in input.resource_changes
	some action in rc.change.actions
	action in {"create", "update", "delete"}
}

# Guardrail 1: Hard Zero-Destroy & Zero-Replace on Protected Resources
# Note: `removed { lifecycle { destroy = false } }` emits ["forget"], not "delete".
deny contains msg if {
	some rc in input.resource_changes
	rc.type in protected_no_delete_types
	"delete" in rc.change.actions
	msg := sprintf(
		"[PLAN-SAFE-001] Destructive action (%v) is blocked on protected resource '%s' (%s). Use archived: true or an explicit removed { lifecycle { destroy = false } } state detachment instead.",
		[rc.change.actions, rc.address, rc.type],
	)
}

# Guardrail 2: Control-Plane Self-Lockout Prevention
deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_actions_organization_permissions"
	rc.change.after.enabled_repositories == "none"
	msg := sprintf(
		"[PLAN-SAFE-002] Resource '%s' sets enabled_repositories='none', which would lock out GitHub Actions CI/CD pipelines across the organization.",
		[rc.address],
	)
}

deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_repository"
	rc.change.after.name == "platform-github"
	rc.change.after.archived == true
	msg := sprintf(
		"[PLAN-SAFE-002] Control-plane repository '%s' ('platform-github') cannot be archived via IaC apply.",
		[rc.address],
	)
}

# Guardrail 3: Post-Plan Tier 1 Invariant Verification (Defense in Depth)
deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_repository"
	rc.change.after.visibility == "public"
	msg := sprintf(
		"[PLAN-SAFE-003] Resource '%s' attempts to set visibility='public', violating the Tier 1 no-public-repos baseline.",
		[rc.address],
	)
}

deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_repository"
	rc.change.after.archive_on_destroy == false
	msg := sprintf(
		"[PLAN-SAFE-003] Resource '%s' attempts to set archive_on_destroy=false, violating the Tier 1 repository safety baseline.",
		[rc.address],
	)
}

deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_team_repository"
	rc.change.after.permission == "admin"
	msg := sprintf(
		"[PLAN-SAFE-003] Resource '%s' attempts to grant permission='admin', violating the Tier 1 least-privilege team baseline.",
		[rc.address],
	)
}

deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_organization_settings"
	rc.change.after.members_can_create_public_repositories == true
	msg := sprintf(
		"[PLAN-SAFE-003] Resource '%s' attempts to set members_can_create_public_repositories=true.",
		[rc.address],
	)
}

deny contains msg if {
	some rc in input.resource_changes
	rc.type == "github_organization_settings"
	rc.change.after.members_can_create_public_pages == true
	msg := sprintf(
		"[PLAN-SAFE-003] Resource '%s' attempts to set members_can_create_public_pages=true.",
		[rc.address],
	)
}

# Guardrail 4: Blast-Radius Mutation Ceiling
deny contains msg if {
	input.resource_changes
	not input.break_glass_override == true
	max_changes := object.get(input, "max_mutating_changes", 25)
	total_mutations := count(mutating_addresses)
	total_mutations > max_changes
	msg := $"[PLAN-SAFE-004] Plan mutates {total_mutations} resources, exceeding the single-apply blast-radius ceiling ({max_changes}). Apply in smaller targeted batches or approve an explicit break-glass bulk wave."
}

# Informational Warning: Highlight sub-resource deletions for human review
warn contains msg if {
	some rc in input.resource_changes
	not rc.type in protected_no_delete_types
	"delete" in rc.change.actions
	msg := sprintf(
		"[PLAN-WARN-001] Plan deletes or replaces sub-resource '%s' (%s) with actions %v; verify this removal is intentional before approving apply.",
		[rc.address, rc.type, rc.change.actions],
	)
}
