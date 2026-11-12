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

module "step_functions" {
  source = "./modules/step_functions"

  name_prefix            = local.name_prefix
  input_bucket_name      = module.s3.input_bucket_name
  translate_function_arn = module.lambda.translate_function_arn
  bedrock_function_arn   = module.lambda.bedrock_function_arn
  completion_topic_arn   = module.sns.completion_topic_arn
  failure_topic_arn      = module.sns.failure_topic_arn
  kms_key_arn            = module.kms.key_arn
  log_retention_days     = var.log_retention_days
  log_level              = var.sfn_log_level
}
