# Serverless Document Translation & Standardization

Production-grade Terraform configuration and Python Lambda source code implementing an event-driven document translation and transcreation pipeline on AWS.

## Architecture

```text
S3 Input Bucket (<lang>/doc.txt)
   │
   ▼  (S3 EventBridge Notification: Object Created, size > 0)
Amazon EventBridge Rule ──(failed trigger)──▶ SQS Dead-Letter Queue
   │
   ▼
AWS Step Functions (STANDARD State Machine)
   ├─▶ 1. Lambda: BaseTranslate (Amazon Translate, byte-safe chunking)
   │       └─ writes intermediate translation to S3 Output Bucket (intermediate/...)
   ├─▶ 2. Lambda: BedrockStandardize (Amazon Bedrock Converse API)
   │       ├─ tone validation, transcreation & domain accuracy review
   │       └─ writes finalized file to S3 Output Bucket (<lang>/<name>_corrected.<ext>)
   └─▶ 3. Amazon SNS
           ├─ Completion topic (success metadata & S3 URIs)
           └─ Alerts topic (pipeline failures + CloudWatch alarms)
```

## Repository Structure

```text
.
├── src/
│   ├── common.py              # S3 key/language parsing, UTF-8 byte chunking, JSON logging
│   ├── translate_handler.py   # Step 1 Lambda: Amazon Translate base translation
│   ├── bedrock_handler.py     # Step 2 Lambda: Amazon Bedrock transcreation & _corrected output
│   └── requirements.txt
├── tests/
│   ├── test_common.py
│   ├── test_translate_handler.py
│   └── test_bedrock_handler.py
└── terraform/
    ├── versions.tf
    ├── providers.tf
    ├── variables.tf
    ├── main.tf
    ├── outputs.tf
    ├── terraform.tfvars.example
    ├── templates/
    │   └── state_machine.asl.json.tftpl
    └── modules/
        ├── cloudwatch/        # CloudWatch alarm, log group, and dashboard modules
        ├── eventbridge/       # EventBridge rule & Step Functions target
        ├── iam/               # Reusable IAM role, policy, and attachment module
        ├── kms/               # Customer-managed KMS key with rotation & scoped service policies
        ├── lambda/            # Two least-privilege Python 3.12 Lambdas + X-Ray + CW error alarms
        ├── s3/                # Input, output, and access-logs buckets (SSE-KMS, TLS-only, lifecycle)
        ├── sns/               # KMS-encrypted completion and failure alert topics
        ├── sqs/               # SQS queue & EventBridge Dead-Letter Queue
        └── step-function/     # Step Functions state machine & execution log group
```

## Input Folder Conventions

Upload UTF-8 text documents (`.txt`, `.md`, `.markdown`, `.html`, `.htm`, `.csv`, `.json`, `.xml`, `.yaml`, `.yml`) into the input S3 bucket using either layout:

- `<target_lang>/<path>/<filename>.<ext>` (e.g., `es/legal/nda.txt`) — uses `default_source_language` (`auto` by default).
- `<source_lang>/<target_lang>/<path>/<filename>.<ext>` (e.g., `en/fr/release_notes.md`).

Finalized outputs are written to the output S3 bucket with a `_corrected` suffix before the file extension (e.g., `es/legal/nda_corrected.txt`).

## Deployment

1. Copy and customize variables:
   ```bash
   cp terraform/terraform.tfvars.example terraform/terraform.tfvars
   ```
2. Ensure your chosen `bedrock_model_id` (default `us.anthropic.claude-3-5-sonnet-20241022-v2:0`) is enabled in Amazon Bedrock in your target AWS region.
3. Deploy with Terraform:
   ```bash
   cd terraform
   terraform init
   terraform plan
   terraform apply
   ```

## Local Testing

```bash
python3 -m unittest discover -s tests -v
```
