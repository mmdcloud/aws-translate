output "arn" {
  description = "ARN of the IAM role."
  value       = aws_iam_role.role.arn
}

output "name" {
  description = "Name of the IAM role."
  value       = aws_iam_role.role.name
}

output "policy_arn" {
  description = "ARN of the attached IAM policy."
  value       = aws_iam_policy.policy.arn
}
