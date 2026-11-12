variable "project_name" {
  description = "Short project identifier used for resource naming."
  type        = string
  default     = "doc-translate"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.project_name)) && length(var.project_name) <= 24
    error_message = "project_name must contain only lowercase letters, numbers, and hyphens (max 24 chars)."
  }
}

variable "environment" {
  description = "Deployment environment name (e.g., dev, staging, prod)."
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "aws_region" {
  description = "AWS region where the translation pipeline will be deployed."
  type        = string
  default     = "us-east-1"
}

variable "default_source_language" {
  description = "Default source language code when input S3 key only specifies <target_lang>/<file> ('auto' uses Amazon Translate auto-detection)."
  type        = string
  default     = "auto"
}

variable "supported_target_languages" {
  description = "Allowlisted target language codes corresponding to top-level folders in the input S3 bucket."
  type        = list(string)
  default     = ["es", "fr", "de", "pt", "it", "ja", "ko", "zh", "ar", "hi"]
}

variable "translate_formality" {
  description = "Optional Amazon Translate formality setting: FORMAL, INFORMAL, or empty string for default."
  type        = string
  default     = "FORMAL"

  validation {
    condition     = contains(["", "FORMAL", "INFORMAL"], var.translate_formality)
    error_message = "translate_formality must be '', 'FORMAL', or 'INFORMAL'."
  }
}

variable "translate_terminology_names" {
  description = "Optional list of pre-created Amazon Translate custom terminology resource names."
  type        = list(string)
  default     = []
}

variable "bedrock_model_id" {
  description = "Amazon Bedrock model ID or cross-region inference profile ID used for tone validation, transcreation, and domain accuracy."
  type        = string
  default     = "us.anthropic.claude-3-5-sonnet-20241022-v2:0"
}

variable "brand_tone" {
  description = "Target editorial brand tone passed to Amazon Bedrock during transcreation."
  type        = string
  default     = "professional, clear, empathetic, and culturally natural"
}

variable "domain_context" {
  description = "Domain context and terminology guidance passed to Amazon Bedrock."
  type        = string
  default     = "enterprise technical, product, and business documentation"
}

variable "bedrock_max_tokens" {
  description = "Maximum output tokens per Amazon Bedrock Converse API call."
  type        = number
  default     = 4096
}

variable "bedrock_temperature" {
  description = "Sampling temperature for Amazon Bedrock standardization (lower values improve consistency)."
  type        = number
  default     = 0.2

  validation {
    condition     = var.bedrock_temperature >= 0 && var.bedrock_temperature <= 1
    error_message = "bedrock_temperature must be between 0 and 1."
  }
}

variable "max_file_size_bytes" {
  description = "Maximum accepted input document size in bytes (default 5 MiB)."
  type        = number
  default     = 5242880
}

variable "notification_email" {
  description = "Optional email address to subscribe to completion and failure SNS alert topics. Leave empty to skip email subscription."
  type        = string
  default     = ""
}

variable "s3_force_destroy" {
  description = "Allow Terraform destroy on S3 buckets even when objects exist (recommended false for production)."
  type        = bool
  default     = false
}

variable "enable_s3_access_logging" {
  description = "Enable S3 server access logging to a dedicated access logs bucket."
  type        = bool
  default     = true
}

variable "kms_deletion_window_days" {
  description = "Waiting period in days before KMS key deletion (7-30)."
  type        = number
  default     = 30

  validation {
    condition     = var.kms_deletion_window_days >= 7 && var.kms_deletion_window_days <= 30
    error_message = "kms_deletion_window_days must be between 7 and 30."
  }
}

variable "log_retention_days" {
  description = "CloudWatch Log Group retention period in days for Lambda and Step Functions."
  type        = number
  default     = 90
}

variable "lambda_log_level" {
  description = "Structured log level for Lambda functions."
  type        = string
  default     = "INFO"

  validation {
    condition     = contains(["DEBUG", "INFO", "WARNING", "ERROR"], var.lambda_log_level)
    error_message = "lambda_log_level must be one of: DEBUG, INFO, WARNING, ERROR."
  }
}

variable "translate_lambda_memory_mb" {
  description = "Memory allocation (MB) for the Amazon Translate Lambda function."
  type        = number
  default     = 512
}

variable "translate_lambda_timeout_seconds" {
  description = "Timeout (seconds) for the Amazon Translate Lambda function."
  type        = number
  default     = 120
}

variable "bedrock_lambda_memory_mb" {
  description = "Memory allocation (MB) for the Amazon Bedrock standardization Lambda function."
  type        = number
  default     = 1024
}

variable "bedrock_lambda_timeout_seconds" {
  description = "Timeout (seconds) for the Amazon Bedrock standardization Lambda function."
  type        = number
  default     = 300
}

variable "lambda_reserved_concurrency" {
  description = "Optional reserved concurrent executions per Lambda (-1 disables reservation)."
  type        = number
  default     = -1
}

variable "sfn_log_level" {
  description = "Step Functions execution logging level (ALL, ERROR, FATAL, OFF)."
  type        = string
  default     = "ERROR"

  validation {
    condition     = contains(["ALL", "ERROR", "FATAL", "OFF"], var.sfn_log_level)
    error_message = "sfn_log_level must be one of: ALL, ERROR, FATAL, OFF."
  }
}

variable "additional_tags" {
  description = "Additional resource tags merged into provider default_tags."
  type        = map(string)
  default     = {}
}
