data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition

  name_prefix           = "${var.project_name}-${var.environment}"
  state_machine_name    = "${local.name_prefix}-translation-pipeline"
  eventbridge_rule_name = "${local.name_prefix}-s3-upload-trigger"
  eventbridge_dlq_name  = "${local.name_prefix}-eventbridge-dlq"
  eventbridge_rule_arn  = "arn:${local.partition}:events:${var.aws_region}:${local.account_id}:rule/${local.eventbridge_rule_name}"
  eventbridge_dlq_arn   = "arn:${local.partition}:sqs:${var.aws_region}:${local.account_id}:${local.eventbridge_dlq_name}"
}

module "kms" {
  source = "./modules/kms"

  name_prefix          = local.name_prefix
  account_id           = local.account_id
  partition            = local.partition
  aws_region           = var.aws_region
  deletion_window_days = var.kms_deletion_window_days
}

module "s3" {
  source = "./modules/s3"

  name_prefix           = local.name_prefix
  account_id            = local.account_id
  kms_key_arn           = module.kms.key_arn
  force_destroy         = var.s3_force_destroy
  enable_access_logging = var.enable_s3_access_logging
}

module "sns" {
  source = "./modules/sns"

  name_prefix        = local.name_prefix
  account_id         = local.account_id
  kms_key_arn        = module.kms.key_arn
  notification_email = var.notification_email
}

module "lambda" {
  source = "./modules/lambda"

  name_prefix                 = local.name_prefix
  account_id                  = local.account_id
  partition                   = local.partition
  aws_region                  = var.aws_region
  source_dir                  = "${path.root}/../src"
  package_output_path         = "${path.root}/build/lambda_bundle.zip"
  input_bucket_name           = module.s3.input_bucket_name
  input_bucket_arn            = module.s3.input_bucket_arn
  output_bucket_name          = module.s3.output_bucket_name
  output_bucket_arn           = module.s3.output_bucket_arn
  kms_key_arn                 = module.kms.key_arn
  failure_topic_arn           = module.sns.failure_topic_arn
  log_retention_days          = var.log_retention_days
  log_level                   = var.lambda_log_level
  default_source_language     = var.default_source_language
  supported_target_languages  = var.supported_target_languages
  translate_formality         = var.translate_formality
  translate_terminology_names = var.translate_terminology_names
  max_file_size_bytes         = var.max_file_size_bytes
  bedrock_model_id            = var.bedrock_model_id
  brand_tone                  = var.brand_tone
  domain_context              = var.domain_context
  bedrock_max_tokens          = var.bedrock_max_tokens
  bedrock_temperature         = var.bedrock_temperature
  translate_memory_mb         = var.translate_lambda_memory_mb
  translate_timeout_seconds   = var.translate_lambda_timeout_seconds
  bedrock_memory_mb           = var.bedrock_lambda_memory_mb
  bedrock_timeout_seconds     = var.bedrock_lambda_timeout_seconds
  reserved_concurrency        = var.lambda_reserved_concurrency
}

# ------------------------------------------------------------------------------
# Step Functions IAM Role & State Machine
# ------------------------------------------------------------------------------
data "aws_iam_policy_document" "sfn_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "sfn_policy" {
  statement {
    sid     = "InvokeTranslationLambdas"
    effect  = "Allow"
    actions = ["lambda:InvokeFunction"]
    resources = [
      module.lambda.translate_function_arn,
      "${module.lambda.translate_function_arn}:*",
      module.lambda.bedrock_function_arn,
      "${module.lambda.bedrock_function_arn}:*",
    ]
  }

  statement {
    sid     = "PublishSNSNotifications"
    effect  = "Allow"
    actions = ["sns:Publish"]
    resources = [
      module.sns.completion_topic_arn,
      module.sns.failure_topic_arn,
    ]
  }

  statement {
    sid    = "KMSEncryptDecryptForSNS"
    effect = "Allow"
    actions = [
      "kms:Decrypt",
      "kms:GenerateDataKey*",
    ]
    resources = [module.kms.key_arn]
  }

  statement {
    sid    = "CloudWatchLogsDelivery"
    effect = "Allow"
    actions = [
      "logs:CreateLogDelivery",
      "logs:GetLogDelivery",
      "logs:UpdateLogDelivery",
      "logs:DeleteLogDelivery",
      "logs:ListLogDeliveries",
      "logs:PutResourcePolicy",
      "logs:DescribeResourcePolicies",
      "logs:DescribeLogGroups",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "XRayTracing"
    effect = "Allow"
    actions = [
      "xray:PutTraceSegments",
      "xray:PutTelemetryRecords",
      "xray:GetSamplingRules",
      "xray:GetSamplingTargets",
    ]
    resources = ["*"]
  }
}

module "sfn_iam" {
  source = "./modules/iam"

  role_name          = "${local.name_prefix}-sfn-role"
  role_description   = "Execution role for ${local.state_machine_name} Step Functions state machine."
  assume_role_policy = data.aws_iam_policy_document.sfn_assume_role.json
  policy_name        = "${local.name_prefix}-sfn-policy"
  policy_description = "Least-privilege permissions for Step Functions to invoke Lambdas, publish SNS, and write logs/traces."
  policy             = data.aws_iam_policy_document.sfn_policy.json
}

module "step_function" {
  source = "./modules/step-function"

  name     = local.state_machine_name
  role_arn = module.sfn_iam.arn
  definition = templatefile("${path.root}/templates/state_machine.asl.json.tftpl", {
    translate_function_arn = module.lambda.translate_function_arn
    bedrock_function_arn   = module.lambda.bedrock_function_arn
    completion_topic_arn   = module.sns.completion_topic_arn
    failure_topic_arn      = module.sns.failure_topic_arn
  })
  tracing_enabled       = true
  log_level             = var.sfn_log_level
  log_retention_in_days = var.log_retention_days
  kms_key_id            = module.kms.key_arn

  depends_on = [module.sfn_iam]
}

# ------------------------------------------------------------------------------
# EventBridge Trigger, IAM Role & SQS Dead-Letter Queue
# ------------------------------------------------------------------------------
data "aws_iam_policy_document" "dlq_policy" {
  statement {
    sid       = "AllowEventBridgeSendToDLQ"
    effect    = "Allow"
    actions   = ["sqs:SendMessage"]
    resources = [local.eventbridge_dlq_arn]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [local.eventbridge_rule_arn]
    }
  }
}

module "eventbridge_dlq" {
  source = "./modules/sqs"

  queue_name                 = local.eventbridge_dlq_name
  delay_seconds              = 0
  max_message_size           = 262144
  message_retention_seconds  = 1209600 # 14 days
  visibility_timeout_seconds = 30
  receive_wait_time_seconds  = 0
  kms_master_key_id          = module.kms.key_arn
  policy                     = data.aws_iam_policy_document.dlq_policy.json
}

data "aws_iam_policy_document" "eventbridge_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "eventbridge_policy" {
  statement {
    sid       = "StartTranslationStateMachine"
    effect    = "Allow"
    actions   = ["states:StartExecution"]
    resources = [module.step_function.arn]
  }
}

module "eventbridge_iam" {
  source = "./modules/iam"

  role_name          = "${local.name_prefix}-eventbridge-sfn-role"
  role_description   = "Allows EventBridge rule to start ${local.state_machine_name} executions."
  assume_role_policy = data.aws_iam_policy_document.eventbridge_assume_role.json
  policy_name        = "${local.name_prefix}-eventbridge-sfn-policy"
  policy_description = "Least-privilege permission to invoke the translation Step Functions state machine."
  policy             = data.aws_iam_policy_document.eventbridge_policy.json
}

module "eventbridge" {
  source = "./modules/eventbridge"

  rule_name        = local.eventbridge_rule_name
  rule_description = "Trigger Step Functions translation workflow when a non-empty document is uploaded to the input S3 bucket."
  event_pattern = jsonencode({
    source      = ["aws.s3"]
    detail-type = ["Object Created"]
    detail = {
      bucket = {
        name = [module.s3.input_bucket_name]
      }
      object = {
        size = [{ numeric = [">", 0] }]
      }
    }
  })
  target_id                    = "StartTranslationPipeline"
  target_arn                   = module.step_function.arn
  role_arn                     = module.eventbridge_iam.arn
  dead_letter_arn              = module.eventbridge_dlq.arn
  maximum_event_age_in_seconds = 3600
  maximum_retry_attempts       = 5

  depends_on = [module.eventbridge_iam]
}

# ------------------------------------------------------------------------------
# CloudWatch Alarm for Step Functions Failures
# ------------------------------------------------------------------------------
module "sfn_executions_failed_alarm" {
  source = "./modules/cloudwatch/cloudwatch-alarm"

  alarm_name          = "${local.state_machine_name}-executions-failed"
  alarm_description   = "Triggers when any Step Functions document translation execution fails."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ExecutionsFailed"
  namespace           = "AWS/States"
  period              = 60
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  dimensions = {
    StateMachineArn = module.step_function.arn
  }
  alarm_actions = [module.sns.failure_topic_arn]
}
