variable "image" {
  description = "The Docker image"
  type        = string
}

variable "min_instance_count" {
  description = "Minimum number of instances to keep running"
  type        = number
  default     = 0
}

variable "cpu_idle" {
  description = "Whether to allow CPU to idle when not in use"
  type        = bool
  default     = true
}
