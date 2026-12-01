# =============================================================================
# Module: org-baseline — Organization Runner Groups
# =============================================================================
# Source: config/orgs/<org>/org.yaml -> runner_groups[*]
# Tier 1 Immutable Baseline: allows_public_repositories is always false.
# =============================================================================

resource "github_actions_runner_group" "this" {
  for_each = { for rg in var.org.runner_groups : rg.name => rg }

  name                       = each.value.name
  visibility                 = each.value.visibility
  allows_public_repositories = false

  selected_repository_ids = each.value.visibility == "selected" ? [
    for repo_name in try(each.value.selected_repository_names, []) :
    var.repository_ids_by_name[repo_name]
  ] : null

  restricted_to_workflows = try(each.value.restricted_to_workflows, false)
  selected_workflows      = try(each.value.restricted_to_workflows, false) ? try(each.value.selected_workflows, []) : null
}
