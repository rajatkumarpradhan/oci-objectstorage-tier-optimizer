resource "oci_objectstorage_bucket" "this" {
  compartment_id = var.compartment_id
  namespace      = var.object_storage_namespace
  name           = var.bucket_name
  access_type    = "NoPublicAccess"
  storage_tier   = "Standard"
  # lifecycle transitions need versioning so an object's history survives the move
  versioning    = "Enabled"
  freeform_tags = var.freeform_tags
}

resource "oci_objectstorage_object_lifecycle_policy" "this" {
  namespace = var.object_storage_namespace
  bucket    = oci_objectstorage_bucket.this.name

  rules {
    name        = "to-infrequent-access"
    action      = "INFREQUENT_ACCESS"
    time_amount = var.ia_transition_days
    time_unit   = "DAYS"
    is_enabled  = true
    target      = "objects"
  }

  rules {
    name        = "to-archive"
    action      = "ARCHIVE"
    time_amount = var.archive_transition_days
    time_unit   = "DAYS"
    is_enabled  = true
    target      = "objects"
  }
}
