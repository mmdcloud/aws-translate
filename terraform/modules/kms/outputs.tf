output "key_arn" {
  description = "ARN of the pipeline KMS key."
  value       = aws_kms_key.pipeline.arn
}

output "key_id" {
  description = "ID of the pipeline KMS key."
  value       = aws_kms_key.pipeline.key_id
}

output "alias_arn" {
  description = "ARN of the pipeline KMS key alias."
  value       = aws_kms_alias.pipeline.arn
}
