output "completion_topic_arn" {
  description = "ARN of the SNS topic for completed document translations."
  value       = aws_sns_topic.this["completion"].arn
}

output "failure_topic_arn" {
  description = "ARN of the SNS topic for pipeline failures and CloudWatch alarms."
  value       = aws_sns_topic.this["failure"].arn
}
