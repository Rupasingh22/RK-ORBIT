variable "aws_region" {
  description = "AWS region for RK-ORBIT infrastructure."
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)."
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "vpc_cidr" {
  description = "CIDR block for the RK-ORBIT VPC."
  type        = string
  default     = "10.42.0.0/16"
}

variable "db_instance_class" {
  description = "RDS PostgreSQL instance class."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_name" {
  description = "PostgreSQL database name."
  type        = string
  default     = "rk_orbit_dev"
}

variable "db_username" {
  description = "PostgreSQL master username."
  type        = string
  default     = "rk_orbit_app"
}

variable "db_password" {
  description = "PostgreSQL master password (supply via TF_VAR_db_password or Secrets Manager; never commit)."
  type        = string
  sensitive   = true
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days."
  type        = number
  default     = 30
}
