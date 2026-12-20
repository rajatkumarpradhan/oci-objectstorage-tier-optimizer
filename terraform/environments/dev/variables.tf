variable "tenancy_ocid" {
  description = "Tenancy OCID used to authenticate the provider."
  type        = string

  validation {
    condition     = can(regex("^ocid1\\.tenancy\\.", var.tenancy_ocid))
    error_message = "tenancy_ocid must be an OCI tenancy OCID."
  }
}

variable "region" {
  description = "Region of the bucket."
  type        = string
  default     = "ap-mumbai-1"
}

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
}

variable "bucket_name" {
  description = "Bucket name."
  type        = string
  default     = "audit-logs-archive"
}

variable "ia_transition_days" {
  description = "Days before an untouched object moves to Infrequent Access."
  type        = number
  default     = 30

  validation {
    condition     = var.ia_transition_days >= 30
    error_message = "ia_transition_days must be at least 30."
  }
}

variable "archive_transition_days" {
  description = "Days before an untouched object moves to Archive."
  type        = number
  default     = 90

  validation {
    condition     = var.archive_transition_days > var.ia_transition_days
    error_message = "archive_transition_days must be greater than ia_transition_days."
  }
}
