variable "name_prefix" {
  description = "Naming prefix for S3 buckets."
  type        = string
}

variable "account_id" {
  description = "AWS account ID."
  type        = string
}

variable "kms_key_arn" {
  description = "KMS key ARN used for S3 SSE-KMS encryption."
  type        = string
}

variable "force_destroy" {
  description = "Whether Terraform can destroy non-empty buckets."
  type        = bool
  default     = false
}

variable "enable_access_logging" {
  description = "Enable S3 server access logging to a dedicated logs bucket."
  type        = bool
  default     = true
}
