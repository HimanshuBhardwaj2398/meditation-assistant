# Run offline with Terraform >= 1.7. No Oracle credentials or live API calls.
mock_provider "oci" {
  mock_data "oci_identity_availability_domains" {
    defaults = {
      availability_domains = [{ name = "test:AP-HYDERABAD-1-AD-1" }]
    }
  }
  mock_data "oci_identity_region_subscriptions" {
    defaults = {
      region_subscriptions = [{ is_home_region = true, region_name = "ap-hyderabad-1" }]
    }
  }
  mock_data "oci_core_images" {
    defaults = {
      images = [{ id = "ocid1.image.oc1.ap-hyderabad-1.example" }]
    }
  }
}

variables {
  region           = "ap-hyderabad-1"
  tenancy_ocid     = "ocid1.tenancy.oc1..example"
  compartment_ocid = "ocid1.compartment.oc1..example"
  ssh_public_key   = "ssh-ed25519 example"
  ssh_source       = "192.0.2.20/32"
}

run "hyderabad" {
  command = plan
  assert {
    condition = (
      oci_core_instance.api.availability_domain == "test:AP-HYDERABAD-1-AD-1" &&
      oci_core_instance.api.shape == "VM.Standard.A1.Flex" &&
      oci_core_instance.api.shape_config[0].ocpus == 1 &&
      oci_core_instance.api.shape_config[0].memory_in_gbs == 6 &&
      tonumber(oci_core_instance.api.source_details[0].boot_volume_size_in_gbs) == 50
    )
    error_message = "Expected the planned Hyderabad A1 configuration."
  }
}

run "reject_ashburn" {
  command = plan
  variables { region = "us-ashburn-1" }
  expect_failures = [var.region]
}

run "reject_subscribed_non_home_region" {
  command = plan
  override_data {
    target = data.oci_identity_region_subscriptions.regions
    values = {
      region_subscriptions = [
        { is_home_region = false, region_name = "ap-hyderabad-1" },
        { is_home_region = true, region_name = "ap-mumbai-1" }
      ]
    }
  }
  expect_failures = [oci_core_vcn.api]
}
