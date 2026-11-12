output "input_bucket_name" {
  description = "Name of the S3 input bucket."
  value       = aws_s3_bucket.input.id
}

output "input_bucket_arn" {
  description = "ARN of the S3 input bucket."
  value       = aws_s3_bucket.input.arn
}

output "output_bucket_name" {
  description = "Name of the S3 output bucket for finalized _corrected documents."
  value       = aws_s3_bucket.output.id
}

output "output_bucket_arn" {
  description = "ARN of the S3 output bucket."
  value       = aws_s3_bucket.output.arn
}

output "access_logs_bucket_name" {
  description = "Name of the S3 server access logs bucket (null if disabled)."
  value       = var.enable_access_logging ? aws_s3_bucket.access_logs[0].id : null
}
