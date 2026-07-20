variable "project_name" {
  description = "Base name used for tagging and naming resources"
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for the public subnets"
  type        = list(string)
}

variable "availability_zones" {
  description = "Availability zones to place the public subnets in"
  type        = list(string)
}

variable "eks_cluster_name" {
  description = "Name of the EKS cluster that will use these subnets"
  type        = string
}
