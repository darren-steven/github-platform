# =============================================================================
# Module: org-baseline — Input Variables
# =============================================================================

variable "enterprise" {
  description = "Resolved enterprise configuration from modules/config-resolver."
  type = object({
    slug = string
    security_settings = object({
      enforce_saml_sso                        = bool
      default_repository_permission           = string
      members_can_create_public_repositories  = bool
      secret_scanning_validity_checks_enabled = optional(bool, true)
    })
  })

  validation {
    condition     = var.enterprise.security_settings.members_can_create_public_repositories == false
    error_message = "Tier 1 Baseline Violation: members_can_create_public_repositories must be false."
  }

  validation {
    condition     = contains(["none", "read"], var.enterprise.security_settings.default_repository_permission)
    error_message = "Tier 1 Baseline Violation: default_repository_permission must be 'none' or 'read'."
  }
}

variable "org" {
  description = "Resolved organization configuration from modules/config-resolver."
  type = object({
    organization = object({
      slug              = string
      name              = string
      description       = string
      billing_email     = string
      default_archetype = string
    })
    security_dials = object({
      members_can_create_private_repositories                      = bool
      members_can_create_internal_repositories                     = bool
      members_can_fork_private_repositories                        = bool
      members_can_invite_outside_collaborators                     = bool
      members_can_create_private_pages                             = bool
      deploy_keys_enabled_for_repositories                         = bool
      web_commit_signoff_required                                  = bool
      dependency_graph_enabled_for_new_repositories                = bool
      dependabot_alerts_enabled_for_new_repositories               = bool
      dependabot_security_updates_enabled_for_new_repositories     = bool
      secret_scanning_enabled_for_new_repositories                 = bool
      secret_scanning_push_protection_enabled_for_new_repositories = bool
      secret_scanning_validity_checks_enabled                      = bool
    })
    actions_dials = object({
      allowed_actions                     = string
      enabled_repositories                = string
      enabled_repository_names            = list(string)
      allow_github_owned_actions          = bool
      allow_verified_creator_actions      = bool
      patterns_allowed                    = list(string)
      default_workflow_permissions        = string
      can_approve_pull_request_reviews    = bool
      sha_pinning_required                = bool
      default_job_timeout_minutes         = number
      artifact_retention_days             = number
      enforce_oidc_subject_claim_template = bool
    })
    runner_groups = list(object({
      name                      = string
      visibility                = string
      allow_public_repositories = bool
      selected_repository_names = optional(list(string), [])
      restricted_to_workflows   = optional(bool, false)
      selected_workflows        = optional(list(string), [])
    }))
  })

  validation {
    condition = contains(["all", "none", "selected"], var.org.actions_dials.enabled_repositories) && (
      (var.org.actions_dials.enabled_repositories == "selected" && length(var.org.actions_dials.enabled_repository_names) > 0) ||
      (var.org.actions_dials.enabled_repositories != "selected" && length(var.org.actions_dials.enabled_repository_names) == 0)
    )
    error_message = "actions_dials.enabled_repository_names must contain at least one name when enabled_repositories is 'selected' and must be empty otherwise."
  }

  validation {
    condition     = length(var.org.actions_dials.enabled_repository_names) == length(toset(var.org.actions_dials.enabled_repository_names))
    error_message = "actions_dials.enabled_repository_names must not contain duplicate repository names."
  }

  validation {
    condition = alltrue([
      for name in var.org.actions_dials.enabled_repository_names :
      can(regex("^(\\.github(-private)?|[a-zA-Z0-9][a-zA-Z0-9-_.]{1,99})$", name))
    ])
    error_message = "actions_dials.enabled_repository_names must contain valid GitHub repository names."
  }

  validation {
    condition     = var.org.actions_dials.default_workflow_permissions == "read"
    error_message = "Tier 1 Baseline Violation: default_workflow_permissions must be 'read'."
  }

  validation {
    condition     = var.org.actions_dials.can_approve_pull_request_reviews == false
    error_message = "Tier 1 Baseline Violation: can_approve_pull_request_reviews must be false."
  }
}

variable "repository_ids_by_name" {
  description = "Map of stack-managed repository names to GitHub numeric repository IDs."
  type        = map(number)
  default     = {}
}
