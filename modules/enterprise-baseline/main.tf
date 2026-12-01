# =============================================================================
# Module: enterprise-baseline — Native Enterprise Resources
# =============================================================================
# Source: config/enterprise.yaml -> enterprise, enterprise_defaults.actions
# =============================================================================

data "github_enterprise" "this" {
  slug = local.enterprise_meta.slug
}

data "github_organization" "managed" {
  for_each = toset(local.enterprise_meta.managed_organizations)
  name     = each.value
}

# -----------------------------------------------------------------------------
# Enterprise GitHub Actions Allowed Actions & Least-Privilege Token Permissions
# Source: config/enterprise.yaml -> enterprise_defaults.actions
# -----------------------------------------------------------------------------
resource "github_enterprise_actions_permissions" "this" {
  enterprise_slug       = data.github_enterprise.this.slug
  allowed_actions       = local.enterprise_defaults.actions.allowed_actions
  enabled_organizations = "all"

  dynamic "allowed_actions_config" {
    for_each = local.enterprise_defaults.actions.allowed_actions == "selected" ? [1] : []
    content {
      github_owned_allowed = true
      verified_allowed     = true
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "github_enterprise_actions_workflow_permissions" "this" {
  enterprise_slug                  = data.github_enterprise.this.slug
  default_workflow_permissions     = "read"
  can_approve_pull_request_reviews = false

  lifecycle {
    prevent_destroy = true
  }
}

# -----------------------------------------------------------------------------
# Enterprise Advanced Security & Secret Scanning Validity Checks
# Source: config/enterprise.yaml -> security_settings
# -----------------------------------------------------------------------------
resource "github_enterprise_security_analysis_settings" "this" {
  enterprise_slug                                              = data.github_enterprise.this.slug
  secret_scanning_enabled_for_new_repositories                 = true
  secret_scanning_push_protection_enabled_for_new_repositories = true
  secret_scanning_validity_checks_enabled                      = try(local.security_settings.secret_scanning_validity_checks_enabled, true)

  lifecycle {
    prevent_destroy = true
  }
}

# -----------------------------------------------------------------------------
# Enterprise-Level Actions Runner Groups
# Tier 1 Immutable Baseline: allows_public_repositories is always false.
# -----------------------------------------------------------------------------
resource "github_enterprise_actions_runner_group" "this" {
  for_each = { for rg in local.runner_groups : rg.name => rg }

  enterprise_slug            = data.github_enterprise.this.slug
  name                       = each.value.name
  visibility                 = each.value.visibility
  allows_public_repositories = false

  selected_organization_ids = each.value.visibility == "selected" ? [
    for slug in try(each.value.selected_organizations, []) :
    tonumber(data.github_organization.managed[slug].id)
  ] : null

  restricted_to_workflows = try(each.value.restricted_to_workflows, false)
  selected_workflows      = try(each.value.restricted_to_workflows, false) ? try(each.value.selected_workflows, []) : null
}
