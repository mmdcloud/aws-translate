output "translate_function_arn" {
  description = "ARN of the base translation Lambda function."
  value       = aws_lambda_function.this["translate"].arn
}

output "translate_function_name" {
  description = "Name of the base translation Lambda function."
  value       = aws_lambda_function.this["translate"].function_name
}

output "bedrock_function_arn" {
  description = "ARN of the Bedrock standardization Lambda function."
  value       = aws_lambda_function.this["bedrock"].arn
}

output "bedrock_function_name" {
  description = "Name of the Bedrock standardization Lambda function."
  value       = aws_lambda_function.this["bedrock"].function_name
}
