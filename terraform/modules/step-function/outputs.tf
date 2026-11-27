output "arn" {
  value = aws_sfn_state_machine.state_machine.arn
}

output "name" {
  value = aws_sfn_state_machine.state_machine.name
}

output "log_group_arn" {
  value = aws_cloudwatch_log_group.sfn_log_group.arn
}
