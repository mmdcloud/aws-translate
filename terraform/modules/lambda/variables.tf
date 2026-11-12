variable "name_prefix" {
  description = "Naming prefix for Lambda resources."
  type        = string
}

variable "account_id" {
  description = "AWS account ID."
  type        = string
}

variable "partition" {
  description = "AWS partition."
  type        = string
}

variable "aws_region" {
  description = "AWS region."
  type        = string
}

variable "source_dir" {
  description = "Path to Python Lambda source directory."
  type        = string
}

variable "package_output_path" {
  description = "Output path for generated Lambda deployment zip."
  type        = string
}

variable "input_bucket_name" {
  description = "Input S3 bucket name."
  type        = string
}

variable "input_bucket_arn" {
  description = "Input S3 bucket ARN."
  type        = string
}

variable "output_bucket_name" {
  description = "Output S3 bucket name."
  type        = string
}

variable "output_bucket_arn" {
  description = "Output S3 bucket ARN."
  type        = string
}

variable "kms_key_arn" {
  description = "KMS key ARN for S3, CloudWatch Logs, and environment encryption."
  type        = string
}

variable "failure_topic_arn" {
  description = "SNS topic ARN for CloudWatch Lambda error alarms."
  type        = string
}

variable "log_retention_days" {
  description = "CloudWatch Log Group retention in days."
  type        = number
}

variable "log_level" {
  description = "Lambda structured logging level."
  type        = string
}

variable "default_source_language" {
  description = "Default source language when not specified in S3 key."
  type        = string
}

variable "supported_target_languages" {
  description = "Allowlisted target language codes."
  type        = list(string)
}

variable "translate_formality" {
  description = "Optional Amazon Translate formality setting."
  type        = string
}

variable "translate_terminology_names" {
  description = "Optional Amazon Translate custom terminology names."
  type        = list(string)
}

variable "max_file_size_bytes" {
  description = "Maximum accepted input document size in bytes."
  type        = number
}

variable "bedrock_model_id" {
  description = "Amazon Bedrock model or inference profile ID."
  type        = string
}

variable "brand_tone" {
  description = "Target brand tone passed to Bedrock."
  type        = string
}

variable "domain_context" {
  description = "Domain context passed to Bedrock."
  type        = string
}

variable "bedrock_max_tokens" {
  description = "Max output tokens for Bedrock Converse API."
  type        = number
}

variable "bedrock_temperature" {
  description = "Sampling temperature for Bedrock Converse API."
  type        = number
}

variable "translate_memory_mb" {
  description = "Memory (MB) for translate Lambda."
  type        = number
}

variable "translate_timeout_seconds" {
  description = "Timeout (seconds) for translate Lambda."
  type        = number
}

variable "bedrock_memory_mb" {
  description = "Memory (MB) for Bedrock standardization Lambda."
  type        = number
}

variable "bedrock_timeout_seconds" {
  description = "Timeout (seconds) for Bedrock standardization Lambda."
  type        = number
}

variable "reserved_concurrency" {
  description = "Reserved concurrent executions per Lambda (-1 disables reservation)."
  type        = number
}
