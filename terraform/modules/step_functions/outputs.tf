output "state_machine_arn" {
  description = "ARN of the Step Functions translation pipeline state machine."
  value       = aws_sfn_state_machine.pipeline.arn
}

output "state_machine_name" {
  description = "Name of the Step Functions translation pipeline state machine."
  value       = aws_sfn_state_machine.pipeline.name
}

output "eventbridge_rule_arn" {
  description = "ARN of the EventBridge rule triggering the state machine on S3 uploads."
  value       = aws_cloudwatch_event_rule.s3_object_created.arn
}

output "eventbridge_dlq_arn" {
  description = "ARN of the SQS Dead-Letter Queue for failed EventBridge invocations."
  value       = aws_sqs_queue.eventbridge_dlq.arn
}
