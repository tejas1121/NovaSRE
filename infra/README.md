# NovaSRE Infrastructure

This folder contains the Terraform configuration for the Phase 1 AWS foundation of NovaSRE. It provisions a lightweight VPC, an Amazon EKS cluster, and Amazon ECR repositories for the user, order, and product services, providing the foundation for deploying the NovaSRE microservices.

## Architecture

- Amazon VPC
- Two public subnets across multiple Availability Zones
- Amazon EKS Cluster (`novasre-eks`)
- Managed EKS Node Group (2 × `t3.micro` worker nodes)
- Amazon ECR repositories:
  - `user-service`
  - `order-service`
  - `product-service`

## Prerequisites

- AWS CLI configured with appropriate credentials
- Terraform >= 1.5
- kubectl installed
- AWS IAM permissions to create EKS, EC2, VPC, IAM, and ECR resources

## Deployment

```bash
terraform init
terraform plan -out=tfplan
terraform apply tfplan

aws eks update-kubeconfig --region ap-south-1 --name novasre-eks

kubectl get nodes
```

## Expected Output

After a successful deployment:

- Custom VPC created
- Two public subnets created
- Amazon EKS cluster (`novasre-eks`)
- Managed node group with **2 × t3.micro** worker nodes
- Amazon ECR repositories:
  - `user-service`
  - `order-service`
  - `product-service`

Example:

```bash
$ kubectl get nodes

NAME                                         STATUS   ROLES    AGE   VERSION
ip-10-0-1-166.ap-south-1.compute.internal    Ready    <none>   ...   v1.31.x
ip-10-0-2-6.ap-south-1.compute.internal      Ready    <none>   ...   v1.31.x
```

## Destroy Infrastructure

```bash
terraform destroy
```

> **Warning:** This permanently deletes the VPC, EKS cluster, node group, ECR repositories, and all associated infrastructure.

## Cost Notes

The current configuration uses:

- Amazon EKS control plane
- 2 × `t3.micro` EC2 instances (Free Tier eligible for supported accounts)

To minimize AWS charges, destroy the infrastructure when it is not in use.

## Project Status

- ✅ VPC
- ✅ Networking
- ✅ IAM Roles
- ✅ Amazon ECR
- ✅ Amazon EKS Cluster
- ✅ Managed Node Group
- ✅ Kubernetes Worker Nodes

The infrastructure is now ready for deploying NovaSRE microservices and the observability stack.