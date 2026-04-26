variable "image" {
  description = "The Docker image"
  type        = string
}

module "app" {
  source = "../modules/app"
  image  = var.image
}
