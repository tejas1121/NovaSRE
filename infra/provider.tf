terraform {
  required_version = ">= 1.5.0"

  backend "local" {}
}

provider "aws" {
  region = var.aws_region
}
