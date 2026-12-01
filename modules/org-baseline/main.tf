# =============================================================================
# Module: org-baseline — Organization Settings & GitHub Actions Governance
# =============================================================================

# -----------------------------------------------------------------------------
# Organization Profile, Member Privileges & GHAS Defaults
# Source: config/orgs/<org>/org.yaml -> organization, security_dials
#         config/enterprise.yaml     -> security_settings
# -----------------------------------------------------------------------------
resource "github_organization_settings" "this" {
  billing_email = var.org.organization.billing_email
  name          = var.org.organization.name
  description   = var.org.organization.description

  # Enterprise baseline default repository permission (least privilege: none/read)
  default_repository_permission = var.enterprise.security_settings.default_repository_permission

  # Tier 1 Immutable Baselines: Public repositories and public GitHub Pages are strictly disabled
  members_can_create_public_repositories = false
  members_can_create_public_pages        = false

  # Tier 2 Organization Security & GHAS Dials
  # Explicitly compute members_can_create_repositories so the provider does not default it
  # to true when public, private, and internal creation are all false.
  members_can_create_repositories = (
    var.org.security_dials.members_can_create_private_repositories ||
    var.org.security_dials.members_can_create_internal_repositories
  )
  members_can_create_private_repositories                      = var.org.security_dials.members_can_create_private_repositories
  members_can_create_internal_repositories                     = var.org.security_dials.members_can_create_internal_repositories
  members_can_fork_private_repositories                        = var.org.security_dials.members_can_fork_private_repositories
  members_can_create_pages                                     = var.org.security_dials.members_can_create_private_pages
  members_can_create_private_pages                             = var.org.security_dials.members_can_create_private_pages
  web_commit_signoff_required                                  = var.org.security_dials.web_commit_signoff_required
  dependency_graph_enabled_for_new_repositories                = var.org.security_dials.dependency_graph_enabled_for_new_repositories
  dependabot_alerts_enabled_for_new_repositories               = var.org.security_dials.dependabot_alerts_enabled_for_new_repositories
  dependabot_security_updates_enabled_for_new_repositories     = var.org.security_dials.dependabot_security_updates_enabled_for_new_repositories
  advanced_security_enabled_for_new_repositories               = var.org.security_dials.secret_scanning_enabled_for_new_repositories
  secret_scanning_enabled_for_new_repositories                 = var.org.security_dials.secret_scanning_enabled_for_new_repositories
  secret_scanning_push_protection_enabled_for_new_repositories = var.org.security_dials.secret_scanning_push_protection_enabled_for_new_repositories

  lifecycle {
    prevent_destroy = true
  }
}

# -----------------------------------------------------------------------------
# GitHub Actions Organization Allowed Actions & SHA Pinning
# Source: config/orgs/<org>/org.yaml -> actions_dials
# -----------------------------------------------------------------------------
resource "github_actions_organization_permissions" "this" {
  allowed_actions      = var.org.actions_dials.enabled_repositories == "none" ? null : var.org.actions_dials.allowed_actions
  enabled_repositories = var.org.actions_dials.enabled_repositories
  sha_pinning_required = var.org.actions_dials.sha_pinning_required

  lifecycle {
    prevent_destroy = true

    precondition {
      condition = var.org.actions_dials.enabled_repositories != "selected" || alltrue([
        for name in var.org.actions_dials.enabled_repository_names :
        contains(keys(var.repository_ids_by_name), name)
      ])
      error_message = "Every actions_dials.enabled_repository_names entry must match a repository managed by this stack."
    }
  }

  dynamic "allowed_actions_config" {
    for_each = var.org.actions_dials.enabled_repositories != "none" && var.org.actions_dials.allowed_actions == "selected" ? [1] : []
    content {
      github_owned_allowed = var.org.actions_dials.allow_github_owned_actions
      verified_allowed     = var.org.actions_dials.allow_verified_creator_actions
      patterns_allowed     = var.org.actions_dials.patterns_allowed
    }
  }

  dynamic "enabled_repositories_config" {
    for_each = var.org.actions_dials.enabled_repositories == "selected" ? [1] : []
    content {
      repository_ids = [
        for name in var.org.actions_dials.enabled_repository_names :
        var.repository_ids_by_name[name]
      ]
    }
  }
}

# -----------------------------------------------------------------------------
# GitHub Actions Default GITHUB_TOKEN Permissions
# Tier 1 Immutable Baseline: Read-only token, workflows cannot approve PRs
# Source: config/orgs/<org>/org.yaml -> actions_dials
# -----------------------------------------------------------------------------
resource "github_actions_organization_workflow_permissions" "this" {
  organization_slug                = var.org.organization.slug
  default_workflow_permissions     = "read"
  can_approve_pull_request_reviews = false

  lifecycle {
    prevent_destroy = true
  }
}

# -----------------------------------------------------------------------------
# GitHub Actions OIDC Subject Claim Hardening (Cloud Federation Anti-Spoofing)
# Source: config/orgs/<org>/org.yaml -> actions_dials.enforce_oidc_subject_claim_template
# -----------------------------------------------------------------------------
resource "github_actions_organization_oidc_subject_claim_customization_template" "this" {
  count = var.org.actions_dials.enforce_oidc_subject_claim_template ? 1 : 0

  include_claim_keys = ["repo", "context", "job_workflow_ref"]
}
