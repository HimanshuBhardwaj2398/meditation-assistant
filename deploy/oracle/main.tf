terraform {
  required_version = ">= 1.5"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 7.0"
    }
  }
}

# OCI Resource Manager supplies these three variables in the selected tenancy.
variable "tenancy_ocid" { type = string }
variable "compartment_ocid" { type = string }
variable "region" {
  type = string
  validation {
    condition     = var.region == "ap-hyderabad-1"
    error_message = "Select India South (Hyderabad), the registered home region."
  }
}
variable "ssh_public_key" {
  type = string
  validation {
    condition     = can(regex("^ssh-(ed25519|rsa) ", trimspace(var.ssh_public_key)))
    error_message = "Provide a public OpenSSH key."
  }
}
variable "ssh_source" {
  type        = string
  description = "Trusted administrator IPv4 address in /32 CIDR notation"
  validation {
    condition     = can(cidrnetmask(var.ssh_source)) && endswith(var.ssh_source, "/32")
    error_message = "Restrict SSH to a single IPv4 address."
  }
}
provider "oci" { region = var.region }
data "oci_identity_availability_domains" "home" { compartment_id = var.tenancy_ocid }
data "oci_identity_region_subscriptions" "regions" { tenancy_id = var.tenancy_ocid }

locals {
  shape = "VM.Standard.A1.Flex"
  name  = "meditation-api"
}

data "oci_core_images" "ubuntu" {
  compartment_id           = var.compartment_ocid
  operating_system         = "Canonical Ubuntu"
  operating_system_version = "24.04"
  shape                    = local.shape
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
  filter {
    name   = "display_name"
    values = ["^Canonical-Ubuntu-24.04-.*aarch64.*"]
    regex  = true
  }
}

resource "oci_core_vcn" "api" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = ["10.42.0.0/16"]
  display_name   = local.name
  lifecycle {
    precondition {
      condition     = anytrue([for r in data.oci_identity_region_subscriptions.regions.region_subscriptions : r.is_home_region && r.region_name == var.region])
      error_message = "This tenancy's home region must match the deployment region for Always Free compute."
    }
  }
}

resource "oci_core_internet_gateway" "api" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.api.id
  display_name   = local.name
}
resource "oci_core_route_table" "api" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.api.id
  route_rules {
    destination       = "0.0.0.0/0"
    network_entity_id = oci_core_internet_gateway.api.id
  }
}
resource "oci_core_security_list" "api" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.api.id
  display_name   = local.name
  egress_security_rules {
    protocol    = "all"
    destination = "0.0.0.0/0"
  }
  dynamic "ingress_security_rules" {
    for_each = { 22 = var.ssh_source, 80 = "0.0.0.0/0", 443 = "0.0.0.0/0" }
    content {
      protocol = "6"
      source   = ingress_security_rules.value
      tcp_options {
        min = tonumber(ingress_security_rules.key)
        max = tonumber(ingress_security_rules.key)
      }
    }
  }
  ingress_security_rules {
    source   = "0.0.0.0/0"
    protocol = "1"
    icmp_options {
      type = 3
      code = 4
    }
  }
}
resource "oci_core_subnet" "api" {
  compartment_id    = var.compartment_ocid
  vcn_id            = oci_core_vcn.api.id
  cidr_block        = "10.42.1.0/24"
  route_table_id    = oci_core_route_table.api.id
  security_list_ids = [oci_core_security_list.api.id]
}
resource "oci_core_instance" "api" {
  compartment_id      = var.compartment_ocid
  availability_domain = data.oci_identity_availability_domains.home.availability_domains[0].name
  display_name        = local.name
  shape               = local.shape
  shape_config {
    ocpus         = 1
    memory_in_gbs = 6
  }
  source_details {
    source_type             = "image"
    source_id               = data.oci_core_images.ubuntu.images[0].id
    boot_volume_size_in_gbs = 50
    boot_volume_vpus_per_gb = 10
  }
  create_vnic_details {
    subnet_id        = oci_core_subnet.api.id
    assign_public_ip = true
  }
  metadata = {
    ssh_authorized_keys = trimspace(var.ssh_public_key)
    user_data           = filebase64("${path.module}/cloud-init.yaml")
  }
  lifecycle {
    ignore_changes  = [source_details[0].source_id]
    prevent_destroy = true
  }
}
output "api_ip" { value = oci_core_instance.api.public_ip }
