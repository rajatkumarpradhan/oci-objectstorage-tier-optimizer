# Unit tests for the tiered bucket module. The provider is mocked, so the
# tests plan the resources and assert on planned values without credentials.
mock_provider "oci" {}

variables {
  tenancy_ocid             = "ocid1.tenancy.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  region                   = "ap-mumbai-1"
  compartment_id           = "ocid1.compartment.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  object_storage_namespace = "exampledata"
}

run "plans_two_transitions" {
  command = plan

  assert {
    condition     = module.tiered_bucket.bucket_name == "audit-logs-archive"
    error_message = "the bucket should carry the configured name."
  }

  assert {
    condition     = module.tiered_bucket.bucket_access_type == "NoPublicAccess"
    error_message = "archive buckets must never be public."
  }

  assert {
    condition     = module.tiered_bucket.bucket_versioning == "Enabled"
    error_message = "lifecycle transitions need versioning enabled."
  }

  assert {
    condition     = length(module.tiered_bucket.lifecycle_rules) == 2
    error_message = "both transition rules should be planned."
  }

  assert {
    condition     = module.tiered_bucket.ia_transition_days == 30 && module.tiered_bucket.archive_transition_days == 90
    error_message = "the default schedule should be 30 then 90 days."
  }
}

run "honours_a_longer_schedule" {
  command = plan

  variables {
    ia_transition_days      = 60
    archive_transition_days = 365
  }

  assert {
    condition     = module.tiered_bucket.archive_transition_days == 365
    error_message = "a one year archive move should be accepted."
  }
}

run "rejects_an_archive_move_before_the_ia_move" {
  command = plan

  variables {
    ia_transition_days      = 90
    archive_transition_days = 30
  }

  expect_failures = [var.archive_transition_days]
}

run "rejects_an_ia_move_under_a_month" {
  command = plan

  variables {
    ia_transition_days = 7
  }

  expect_failures = [var.ia_transition_days]
}
