variable "name_prefix" {
  description = "Naming prefix for SNS topics."
  type        = string
}

variable "account_id" {
  description = "AWS account ID."
  type        = string
}

variable "kms_key_arn" {
  description = "KMS key ARN used to encrypt SNS topics."
  type        = string
}

variable "notification_email" {
  description = "Optional email address subscribed to completion and failure alert topics."
  type        = string
  default     = ""
}
