data "google_project" "project" {}

locals {
  project = data.google_project.project
}

module "app" {
  source = "github.com/ingridcapacity/gcp-tf-modules//modules/cloud-run-service?ref=main"

  name               = "post-trading-bid-validation"
  description        = "Post Trading Bid Validation"
  code_repo          = "post-trading-bid-validation"
  image              = var.image

  cpu                = "2000m"
  memory             = "4Gi"

  service_account    = google_service_account.service.email

  cpu_idle           = var.cpu_idle
  min_instance_count = var.min_instance_count
  max_instance_count = 1
}
