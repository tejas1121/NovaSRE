# Root module for provisioning the NovaSRE AWS infrastructure.
# This creates a lightweight VPC, EKS cluster, and ECR repositories for Phase 1.

module "vpc" {
  source = "./modules/vpc"

  project_name        = var.project_name
  vpc_cidr            = var.vpc_cidr
  public_subnet_cidrs = var.public_subnet_cidrs
  availability_zones  = var.availability_zones
  eks_cluster_name    = var.eks_cluster_name
}

module "eks" {
  source = "./modules/eks"

  project_name       = var.project_name
  eks_cluster_name   = var.eks_cluster_name
  kubernetes_version = var.eks_kubernetes_version
  subnet_ids         = module.vpc.public_subnet_ids
  node_instance_type = var.eks_node_instance_type
  desired_nodes      = var.eks_desired_nodes
  min_nodes          = var.eks_min_nodes
  max_nodes          = var.eks_max_nodes

  depends_on = [module.vpc]
}

module "ecr" {
  source = "./modules/ecr"

  project_name = var.project_name
  ecr_services = var.ecr_services
}

