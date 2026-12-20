module "tiered_bucket" {
  source = "../../modules/tiered_bucket"

  compartment_id           = var.compartment_id
  object_storage_namespace = var.object_storage_namespace
  bucket_name              = var.bucket_name
  ia_transition_days       = var.ia_transition_days
  archive_transition_days  = var.archive_transition_days
}
