output "vpc_id" {
  description = "VPC identifier."
  value       = aws_vpc.main.id
}

output "postgres_endpoint" {
  description = "RDS PostgreSQL endpoint address."
  value       = aws_db_instance.postgres.address
}

output "audit_bucket_name" {
  description = "Encrypted S3 bucket for audit log archival."
  value       = aws_s3_bucket.audit_archive.bucket
}

output "readonly_discovery_policy_arn" {
  description = "ARN of the least-privilege read-only discovery IAM policy."
  value       = aws_iam_policy.readonly_discovery.arn
}

output "cloudwatch_log_group" {
  description = "CloudWatch log group for API logs."
  value       = aws_cloudwatch_log_group.api.name
}
