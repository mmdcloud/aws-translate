variable "name_prefix" {
  description = "Naming prefix for the KMS key alias."
  type        = string
}

variable "account_id" {
  description = "AWS account ID."
  type        = string
}

variable "partition" {
  description = "AWS partition (aws, aws-cn, aws-us-gov)."
  type        = string
}

variable "aws_region" {
  description = "AWS region for service principal conditions."
  type        = string
}

variable "deletion_window_days" {
  description = "Number of days before KMS key deletion."
  type        = number
}
