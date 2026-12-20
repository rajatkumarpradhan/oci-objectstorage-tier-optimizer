variable "compartment_id" {
  description = "Compartment that owns the bucket."
  type        = string

  validation {
    condition     = can(regex("^ocid1\\.compartment\\.", var.compartment_id))
    error_message = "compartment_id must be a compartment OCID."
  }
}

variable "object_storage_namespace" {
  description = "Object Storage namespace of the tenancy."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9]{1,64}$", var.object_storage_namespace))
    error_message = "object_storage_namespace must be 1-64 alphanumeric characters."
  }
}

variable "bucket_name" {
  description = "Bucket name."
  type        = string
  default     = "audit-logs-archive"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,62}$", var.bucket_name))
    error_message = "bucket_name must be lowercase alphanumeric with hyphens, 3-63 characters."
  }
}

variable "ia_transition_days" {
  description = "Days before an untouched object moves to Infrequent Access."
  type        = number
  default     = 30

  validation {
    condition     = var.ia_transition_days >= 30 && floor(var.ia_transition_days) == var.ia_transition_days
    error_message = "ia_transition_days must be a whole number of at least 30; OCI bills a 30 day minimum in Standard."
  }
}

variable "archive_transition_days" {
  description = "Days before an untouched object moves to Archive. Must be later than the Infrequent Access move."
  type        = number
  default     = 90

  validation {
    condition     = var.archive_transition_days > var.ia_transition_days && floor(var.archive_transition_days) == var.archive_transition_days
    error_message = "archive_transition_days must be a whole number greater than ia_transition_days."
  }
}

variable "freeform_tags" {
  description = "Free-form tags applied to the bucket."
  type        = map(string)
  default     = {}
}
