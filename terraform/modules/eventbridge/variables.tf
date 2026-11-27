variable "rule_name" {}
variable "rule_description" {}
variable "event_pattern" {}
variable "target_arn" {}
variable "target_id" {}
variable "role_arn" {
  type    = string
  default = null
}
variable "dead_letter_arn" {
  type    = string
  default = null
}
variable "maximum_event_age_in_seconds" {
  type    = number
  default = 3600
}
variable "maximum_retry_attempts" {
  type    = number
  default = null
}
variable "tags" {
  type    = map(string)
  default = {}
}
