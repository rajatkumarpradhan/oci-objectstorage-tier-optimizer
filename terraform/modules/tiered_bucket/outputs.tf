output "bucket_name" {
  description = "Name of the bucket."
  value       = oci_objectstorage_bucket.this.name
}

output "bucket_access_type" {
  description = "Access type of the bucket."
  value       = oci_objectstorage_bucket.this.access_type
}

output "bucket_versioning" {
  description = "Versioning state of the bucket."
  value       = oci_objectstorage_bucket.this.versioning
}

output "lifecycle_rules" {
  description = "Names of the lifecycle transition rules."
  value       = [for rule in oci_objectstorage_object_lifecycle_policy.this.rules : rule.name]
}

output "ia_transition_days" {
  description = "Days before the move to Infrequent Access."
  value       = var.ia_transition_days
}

output "archive_transition_days" {
  description = "Days before the move to Archive."
  value       = var.archive_transition_days
}
