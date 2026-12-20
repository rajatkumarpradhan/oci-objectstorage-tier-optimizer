output "bucket_name" {
  description = "Name of the bucket."
  value       = module.tiered_bucket.bucket_name
}

output "lifecycle_rules" {
  description = "Names of the lifecycle transition rules."
  value       = module.tiered_bucket.lifecycle_rules
}

output "ia_transition_days" {
  description = "Days before the move to Infrequent Access."
  value       = module.tiered_bucket.ia_transition_days
}

output "archive_transition_days" {
  description = "Days before the move to Archive."
  value       = module.tiered_bucket.archive_transition_days
}
