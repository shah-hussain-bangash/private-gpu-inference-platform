terraform {
  required_version = ">= 1.6, < 2.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.49"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

variable "project_id" { type = string }
variable "region" { type = string }
variable "zone" {
  type    = string
  default = ""
}
variable "regional_zones" {
  type    = set(string)
  default = []
}
locals {
  regional = length(var.regional_zones) > 0
  location = local.regional ? var.region : var.zone
}
variable "network" { type = string }
variable "subnetwork" { type = string }
variable "pod_secondary_range" { type = string }
variable "service_secondary_range" { type = string }
variable "node_service_account" { type = string }
variable "control_plane_cidr" { type = string }
variable "control_plane_client_cidr" { type = string }

resource "google_container_cluster" "private_inference" {
  name                     = "private-inference-staging"
  location                 = local.location
  node_locations           = local.regional ? var.regional_zones : null
  network                  = var.network
  subnetwork               = var.subnetwork
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = true
  networking_mode          = "VPC_NATIVE"
  logging_service          = "logging.googleapis.com/kubernetes"
  monitoring_service       = "monitoring.googleapis.com/kubernetes"
  datapath_provider        = "ADVANCED_DATAPATH"

  lifecycle {
    precondition {
      condition = local.regional ? (
        length(var.regional_zones) >= 3 && alltrue([for zone in var.regional_zones : startswith(zone, "${var.region}-")])
        ) : startswith(var.zone, "${var.region}-")
      error_message = "Choose one staging zone or at least three regional node locations within the selected region."
    }
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = var.pod_secondary_range
    services_secondary_range_name = var.service_secondary_range
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = var.control_plane_cidr
  }

  master_authorized_networks_config {
    private_endpoint_enforcement_enabled = true
    cidr_blocks {
      cidr_block   = var.control_plane_client_cidr
      display_name = "approved-administration"
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  release_channel {
    channel = "REGULAR"
  }
}

resource "google_container_node_pool" "gateway" {
  name       = "gateway"
  location   = local.location
  cluster    = google_container_cluster.private_inference.name
  node_count = local.regional ? 1 : 2

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = "e2-standard-4"
    image_type      = "COS_CONTAINERD"
    service_account = var.node_service_account
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]

    workload_metadata_config {
      mode = "GKE_METADATA"
    }

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }
}

resource "google_container_node_pool" "l4" {
  name               = "inference-l4"
  location           = local.location
  cluster            = google_container_cluster.private_inference.name
  initial_node_count = 1

  autoscaling {
    min_node_count       = local.regional ? null : 0
    max_node_count       = local.regional ? null : 4
    total_min_node_count = local.regional ? 0 : null
    total_max_node_count = local.regional ? 4 : null
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = "g2-standard-8"
    image_type      = "COS_CONTAINERD"
    service_account = var.node_service_account
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    labels = {
      private-inference-gpu = "true"
    }

    guest_accelerator {
      type  = "nvidia-l4"
      count = 1

      gpu_driver_installation_config {
        gpu_driver_version = "DEFAULT"
      }
    }

    taint {
      key    = "nvidia.com/gpu"
      value  = "present"
      effect = "NO_SCHEDULE"
    }

    workload_metadata_config {
      mode = "GKE_METADATA"
    }
  }
}

output "cluster_name" { value = google_container_cluster.private_inference.name }
