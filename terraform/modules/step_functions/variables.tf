variable "name_prefix" {
  description = "Naming prefix for Step Functions and EventBridge resources."
  type        = string
}

variable "input_bucket_name" {
  description = "Name of the S3 input bucket whose Object Created events trigger the pipeline."
  type        = string
}

variable "translate_function_arn" {
  description = "ARN of the base translation Lambda function."
  type        = string
}

variable "bedrock_function_arn" {
  description = "ARN of the Bedrock standardization Lambda function."
  type        = string
}

variable "completion_topic_arn" {
  description = "ARN of the SNS topic for completion alerts."
  type        = string
}

variable "failure_topic_arn" {
  description = "ARN of the SNS topic for failure and alarm alerts."
  type        = string
}

variable "kms_key_arn" {
  description = "KMS key ARN for CloudWatch Logs, SQS DLQ, and SNS encryption."
  type        = string
}

variable "log_retention_days" {
  description = "CloudWatch Log Group retention in days."
  type        = number
}

variable "log_level" {
  description = "Step Functions logging level (ALL, ERROR, FATAL, OFF)."
  type        = string
}
