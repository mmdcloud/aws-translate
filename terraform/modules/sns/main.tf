locals {
  topics = {
    completion = {
      name         = "${var.name_prefix}-translation-completed"
      display_name = "Document Translation Completed"
    }
    failure = {
      name         = "${var.name_prefix}-translation-alerts"
      display_name = "Document Translation Alerts"
    }
  }
}

resource "aws_sns_topic" "this" {
  for_each = local.topics

  name              = each.value.name
  display_name      = each.value.display_name
  kms_master_key_id = var.kms_key_arn
}

data "aws_iam_policy_document" "topic_policy" {
  for_each = aws_sns_topic.this

  statement {
    sid    = "DenyInsecureTransport"
    effect = "Deny"

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    actions   = ["sns:Publish"]
    resources = [each.value.arn]

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }

  statement {
    sid    = "AllowAccountAndCloudWatchAlarms"
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com"]
    }

    actions   = ["sns:Publish"]
    resources = [each.value.arn]

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "this" {
  for_each = aws_sns_topic.this

  arn    = each.value.arn
  policy = data.aws_iam_policy_document.topic_policy[each.key].json
}

resource "aws_sns_topic_subscription" "email" {
  for_each = var.notification_email != "" ? aws_sns_topic.this : {}

  topic_arn = each.value.arn
  protocol  = "email"
  endpoint  = var.notification_email
}
