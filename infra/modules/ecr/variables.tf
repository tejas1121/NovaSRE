variable "project_name" {
  description = "Base name used for naming ECR repositories"
  type        = string
}

variable "ecr_services" {
  description = "List of service names for which ECR repositories should be created"
  type        = list(string)
}
