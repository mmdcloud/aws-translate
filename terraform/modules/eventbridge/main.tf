# EventBridge Rule Configuration
resource "aws_cloudwatch_event_rule" "rule" {
  name          = var.rule_name
  description   = var.rule_description
  event_pattern = var.event_pattern
  tags          = var.tags
}

# EventBridge Target Configuration
resource "aws_cloudwatch_event_target" "target" {
  rule      = aws_cloudwatch_event_rule.rule.name
  target_id = var.target_id
  arn       = var.target_arn
  role_arn  = var.role_arn

  dynamic "retry_policy" {
    for_each = var.maximum_retry_attempts != null ? [1] : []
    content {
      maximum_event_age_in_seconds = var.maximum_event_age_in_seconds
      maximum_retry_attempts       = var.maximum_retry_attempts
    }
  }

  dynamic "dead_letter_config" {
    for_each = var.dead_letter_arn != null ? [var.dead_letter_arn] : []
    content {
      arn = dead_letter_config.value
    }
  }
}
