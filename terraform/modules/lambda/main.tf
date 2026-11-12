data "archive_file" "lambda_bundle" {
  type        = "zip"
  source_dir  = var.source_dir
  output_path = var.package_output_path
  excludes    = ["__pycache__", "*.pyc", ".pytest_cache", "requirements.txt"]
}

locals {
  functions = {
    translate = {
      name        = "${var.name_prefix}-base-translate"
      description = "Step 1: Parse S3 language folder and generate base translation via Amazon Translate."
      handler     = "translate_handler.lambda_handler"
      memory_size = var.translate_memory_mb
      timeout     = var.translate_timeout_seconds
      environment = {
        LOG_LEVEL                   = var.log_level
        OUTPUT_BUCKET               = var.output_bucket_name
        DEFAULT_SOURCE_LANGUAGE     = var.default_source_language
        SUPPORTED_TARGET_LANGUAGES  = join(",", var.supported_target_languages)
        TRANSLATE_FORMALITY         = var.translate_formality
        TRANSLATE_TERMINOLOGY_NAMES = join(",", var.translate_terminology_names)
        MAX_FILE_SIZE_BYTES         = tostring(var.max_file_size_bytes)
      }
    }
    bedrock = {
      name        = "${var.name_prefix}-bedrock-standardize"
      description = "Step 2: Validate tone, transcreate, and enforce domain accuracy via Amazon Bedrock."
      handler     = "bedrock_handler.lambda_handler"
      memory_size = var.bedrock_memory_mb
      timeout     = var.bedrock_timeout_seconds
      environment = {
        LOG_LEVEL                      = var.log_level
        BEDROCK_MODEL_ID               = var.bedrock_model_id
        BRAND_TONE                     = var.brand_tone
        DOMAIN_CONTEXT                 = var.domain_context
        BEDROCK_MAX_TOKENS             = tostring(var.bedrock_max_tokens)
        BEDROCK_TEMPERATURE            = tostring(var.bedrock_temperature)
        DELETE_INTERMEDIATE_ON_SUCCESS = "true"
      }
    }
  }
}

resource "aws_cloudwatch_log_group" "lambda" {
  for_each = local.functions

  name              = "/aws/lambda/${each.value.name}"
  retention_in_days = var.log_retention_days
  kms_key_id        = var.kms_key_arn
}

data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  for_each = local.functions

  name               = "${each.value.name}-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

# Shared least-privilege logging, X-Ray, and KMS permissions
data "aws_iam_policy_document" "lambda_base" {
  for_each = local.functions

  statement {
    sid    = "CloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["${aws_cloudwatch_log_group.lambda[each.key].arn}:*"]
  }

  statement {
    sid    = "XRayTracing"
    effect = "Allow"
    actions = [
      "xray:PutTraceSegments",
      "xray:PutTelemetryRecords",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "KMSPipelineKey"
    effect = "Allow"
    actions = [
      "kms:Decrypt",
      "kms:GenerateDataKey*",
      "kms:DescribeKey",
    ]
    resources = [var.kms_key_arn]
  }
}

resource "aws_iam_role_policy" "lambda_base" {
  for_each = local.functions

  name   = "${each.value.name}-base-policy"
  role   = aws_iam_role.lambda[each.key].id
  policy = data.aws_iam_policy_document.lambda_base[each.key].json
}

# Step 1 Translate Lambda specific permissions
data "aws_iam_policy_document" "translate_specific" {
  statement {
    sid       = "ReadSourceDocuments"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["${var.input_bucket_arn}/*"]
  }

  statement {
    sid       = "WriteIntermediateTranslations"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${var.output_bucket_arn}/intermediate/*"]
  }

  statement {
    sid    = "AmazonTranslateAndLanguageDetection"
    effect = "Allow"
    actions = [
      "translate:TranslateText",
      "translate:GetTerminology",
      "comprehend:DetectDominantLanguage",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "translate_specific" {
  name   = "${local.functions["translate"].name}-service-policy"
  role   = aws_iam_role.lambda["translate"].id
  policy = data.aws_iam_policy_document.translate_specific.json
}

# Step 2 Bedrock Lambda specific permissions
data "aws_iam_policy_document" "bedrock_specific" {
  statement {
    sid    = "ReadSourceAndIntermediate"
    effect = "Allow"
    actions = [
      "s3:GetObject",
    ]
    resources = [
      "${var.input_bucket_arn}/*",
      "${var.output_bucket_arn}/intermediate/*",
    ]
  }

  statement {
    sid       = "WriteCorrectedDocuments"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = ["${var.output_bucket_arn}/*"]
  }

  statement {
    sid       = "CleanupIntermediateTranslations"
    effect    = "Allow"
    actions   = ["s3:DeleteObject"]
    resources = ["${var.output_bucket_arn}/intermediate/*"]
  }

  statement {
    sid    = "InvokeBedrockModels"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = [
      "arn:${var.partition}:bedrock:*::foundation-model/*",
      "arn:${var.partition}:bedrock:${var.aws_region}:${var.account_id}:inference-profile/*",
    ]
  }
}

resource "aws_iam_role_policy" "bedrock_specific" {
  name   = "${local.functions["bedrock"].name}-service-policy"
  role   = aws_iam_role.lambda["bedrock"].id
  policy = data.aws_iam_policy_document.bedrock_specific.json
}

resource "aws_lambda_function" "this" {
  for_each = local.functions

  function_name                  = each.value.name
  description                    = each.value.description
  role                           = aws_iam_role.lambda[each.key].arn
  runtime                        = "python3.12"
  handler                        = each.value.handler
  filename                       = data.archive_file.lambda_bundle.output_path
  source_code_hash               = data.archive_file.lambda_bundle.output_base64sha256
  memory_size                    = each.value.memory_size
  timeout                        = each.value.timeout
  reserved_concurrent_executions = var.reserved_concurrency >= 0 ? var.reserved_concurrency : null
  kms_key_arn                    = var.kms_key_arn

  environment {
    variables = each.value.environment
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [
    aws_cloudwatch_log_group.lambda,
    aws_iam_role_policy.lambda_base,
  ]
}

resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  for_each = aws_lambda_function.this

  alarm_name          = "${each.value.function_name}-errors"
  alarm_description   = "Triggers when ${each.value.function_name} records Lambda invocation errors."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 60
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = each.value.function_name
  }

  alarm_actions = [var.failure_topic_arn]
}
