output "input_bucket_name" {
  description = "Upload source documents into language-specific folders here (e.g., es/document.txt or en/es/document.txt)."
  value       = module.s3.input_bucket_name
}

output "output_bucket_name" {
  description = "Destination S3 bucket where finalized *_corrected.<ext> documents are written."
  value       = module.s3.output_bucket_name
}

output "access_logs_bucket_name" {
  description = "S3 server access logs bucket name (null if access logging is disabled)."
  value       = module.s3.access_logs_bucket_name
}

output "state_machine_arn" {
  description = "ARN of the AWS Step Functions document translation & standardization state machine."
  value       = module.step_functions.state_machine_arn
}

output "translate_lambda_name" {
  description = "Name of the Amazon Translate base translation Lambda function."
  value       = module.lambda.translate_function_name
}

output "bedrock_lambda_name" {
  description = "Name of the Amazon Bedrock standardization Lambda function."
  value       = module.lambda.bedrock_function_name
}

output "completion_sns_topic_arn" {
  description = "SNS topic ARN receiving translation completion notifications."
  value       = module.sns.completion_topic_arn
}

output "failure_sns_topic_arn" {
  description = "SNS topic ARN receiving translation failures and CloudWatch alarm alerts."
  value       = module.sns.failure_topic_arn
}

output "kms_key_arn" {
  description = "Customer-managed KMS key ARN encrypting S3, SNS, SQS, Lambda env vars, and CloudWatch Logs."
  value       = module.kms.key_arn
}

output "eventbridge_dlq_arn" {
  description = "SQS Dead-Letter Queue ARN for failed EventBridge-to-Step-Functions triggers."
  value       = module.step_functions.eventbridge_dlq_arn
}
