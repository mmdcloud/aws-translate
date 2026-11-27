output "rule_arn" {
  value = aws_cloudwatch_event_rule.rule.arn
}

output "rule_name" {
  value = aws_cloudwatch_event_rule.rule.name
}

output "target_id" {
  value = aws_cloudwatch_event_target.target.target_id
}
