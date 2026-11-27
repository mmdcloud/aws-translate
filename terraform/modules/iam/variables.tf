variable "role_name" {
  description = "Name of the IAM role."
  type        = string
}

variable "role_description" {
  description = "Description of the IAM role."
  type        = string
  default     = ""
}

variable "assume_role_policy" {
  description = "IAM assume role policy JSON document."
  type        = string
}

variable "policy_name" {
  description = "Name of the IAM policy."
  type        = string
}

variable "policy_description" {
  description = "Description of the IAM policy."
  type        = string
  default     = ""
}

variable "policy" {
  description = "IAM permissions policy JSON document."
  type        = string
}

variable "tags" {
  description = "Resource tags applied to IAM role and policy."
  type        = map(string)
  default     = {}
}
