variable "project_name" {
  description = "Base name used for tagging and naming resources"
  type        = string
}

variable "eks_cluster_name" {
  description = "Name of the EKS cluster"
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version for the EKS cluster"
  type        = string
}

variable "subnet_ids" {
  description = "Subnet IDs where the EKS cluster and node group should be created"
  type        = list(string)
}

variable "node_instance_type" {
  description = "EC2 instance type for EKS worker nodes"
  type        = string
}

variable "desired_nodes" {
  description = "Desired number of EKS worker nodes"
  type        = number
}

variable "min_nodes" {
  description = "Minimum number of EKS worker nodes"
  type        = number
}

variable "max_nodes" {
  description = "Maximum number of EKS worker nodes"
  type        = number
}
