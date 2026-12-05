# Bedrock Multi-Agent Support System

A deployable customer-support demonstration built with Amazon Bedrock, Amazon Bedrock AgentCore Runtime and Gateway, Strands Agents, and DynamoDB-backed conversation memory.

## What it does

- Uses Claude Haiku 4.5 through Amazon Bedrock.
- Runs a supervisor and two specialist agents (customer lookup and notifications) on AgentCore Runtime.
- Exposes `get_customer_record` and `send_notification` as MCP tools through AgentCore Gateway.
- Persists the last four conversation turns per Runtime session in DynamoDB.
- Writes structured invocation and tool-completion logs to the AgentCore Runtime CloudWatch log group.

All customer records are fictional. Notification delivery publishes to an SNS topic; the topic has no email or SMS subscriptions by default.

## Architecture

```text
Caller
  │ IAM-authenticated AgentCore Runtime invocation
  ▼
AgentCore Runtime (Python 3.13 / Strands)
  ├─ Supervisor agent ── routes requests to ──┬─ Customer specialist
  │                                            └─ Notification specialist
  ├─ DynamoDB session history                    │
  └─ MCP client ── AgentCore Gateway ────────────┤
                                                  ├─ get_customer_record → Lambda
                                                  └─ send_notification → Lambda → SNS
  └─ CloudWatch Runtime logs (invocation and tool-completion events)
                     │
                     └─ Bedrock Claude Haiku 4.5 inference
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the trust boundaries, resource layout, and sequence.
For a production-focused decision record, Cedar policy templates, incident runbook, and evaluation gates, see the [Enterprise Agent Deployment Architecture Review](docs/enterprise-architecture-review.md).

## Prerequisites

- An AWS sandbox account and AWS CLI v2 credentials configured with an approved profile.
- An AWS Region that supports AgentCore Runtime and Gateway. The example uses **`us-west-2`**.
- Node.js 20.12+ and npm for the AgentCore CLI; Python 3.13 and `uv` for the runtime project.
- AWS SAM CLI for the Gateway tools Lambda and SNS topic.
- Permissions to create AgentCore resources, IAM roles, Lambda, SNS, DynamoDB, and CloudWatch resources.
- Bedrock model access for **`us.anthropic.claude-haiku-4-5-20251001-v1:0`** in the selected Region.

The code never contains AWS access keys. Locally, use an AWS profile or your organization's credential provider; deployed resources use IAM execution roles.

## Setup and deployment

Run commands from this repository root. In PowerShell, use `npm.cmd` if the `npm` PowerShell script is blocked by execution policy.

### 1. Select and verify your AWS identity

```powershell
$env:AWS_PROFILE = "your-sandbox-profile"
$env:AWS_REGION = "us-west-2"
$env:AWS_DEFAULT_REGION = $env:AWS_REGION
aws sso login --profile $env:AWS_PROFILE
aws sts get-caller-identity
```

Review the account and Region before creating resources. Bedrock inference, Lambda, DynamoDB, SNS, CloudWatch, and AgentCore may incur charges.

### 2. Deploy the Gateway tool Lambda

```powershell
sam build --template-file gateway\template.yaml
sam deploy --guided --template-file gateway\template.yaml --region $env:AWS_REGION
```

Use a stack name such as `bedrock-multi-agent-tools` and allow SAM to create the required deployment role. Save the `ToolFunctionArn` output; it is needed in the next step. The stack creates a fictional-record lookup Lambda, an SNS topic, and a least-privilege Lambda publish policy.

### 3. Install dependencies and configure AgentCore

```powershell
uv sync --project app\agent
npm.cmd install --global @aws/agentcore
agentcore --version
```

The checked-in `agentcore\agentcore.json` defines an IAM-authorized Runtime. Add the Gateway and its Lambda target:

```powershell
agentcore add gateway --name EnterpriseTools --authorizer-type NONE --description "Customer lookup and notification tools"
```

Update `gateway\target.json` by replacing `REPLACE_WITH_TOOL_FUNCTION_ARN` with the `ToolFunctionArn` output from SAM, then add the target and deploy:

```powershell
agentcore add gateway-target --gateway EnterpriseTools --target-configuration file://gateway/target.json
agentcore deploy --region $env:AWS_REGION
```

The Gateway is configured with `NONE` inbound auth to keep this educational walkthrough straightforward. The Runtime itself requires AWS IAM authentication. Do not expose the Gateway endpoint as a production service without replacing `NONE` with an approved inbound authorizer and reviewing tool authorization.

The CDK app creates the DynamoDB session table, grants the Runtime access only to that table, and injects its name into the Runtime. The AgentCore CLI supplies the Gateway URL to the Runtime as `AGENTCORE_GATEWAY_ENTERPRISETOOLS_URL`.

### 4. Invoke and verify

```powershell
agentcore status --json
agentcore invoke --runtime orchestrator --session-id support-demo-000000000000000000000001 --payload '{"prompt":"Look up customer CUST-1001 and summarize the record.","session_id":"support-demo-000000000000000000000001"}'
agentcore invoke --runtime orchestrator --session-id support-demo-000000000000000000000001 --payload '{"prompt":"What was the customer ID I asked about?","session_id":"support-demo-000000000000000000000001"}'
agentcore logs runtime --name orchestrator --since 15m
```

The first request should use `get_customer_record`; the follow-up should use persisted session context. Invocation logs include a generated request ID, session ID, elapsed time, and status; they deliberately exclude user prompts, customer records, notification content, and model answers.

You can test the Gateway tools directly with the AgentCore CLI's gateway invocation commands or by calling the deployed agent. Tool names are listed in the Gateway's MCP `tools/list` response.

## Local checks

```powershell
$env:PYTHONPATH = "app\agent"
uv run --project app\agent pytest app\agent\tests tests\test_gateway_handler.py
uv run --project app\agent ruff check app\agent
```

The tests cover request validation, session-history formatting, and the business tool handler's validation/dispatch logic without making live AWS calls. A live deployment is required to verify Bedrock inference, Gateway routing, and CloudWatch delivery.

## Cleanup

Remove only resources created for this sample, in the account and Region used for deployment:

```powershell
agentcore remove all --yes
agentcore deploy --yes --region $env:AWS_REGION
sam delete --stack-name bedrock-multi-agent-tools --region $env:AWS_REGION
```

Confirm each stack and resource is gone. Avoid deleting shared CDK bootstrap resources or shared CloudWatch log groups.

## Configuration

| Setting | Default | Description |
|---|---|---|
| Region | `us-west-2` | Set with `AWS_REGION` / `AWS_DEFAULT_REGION`. |
| Model | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | Claude inference profile; change `MODEL_ID` in `app/agent/main.py` only after checking regional availability and IAM access. |
| Gateway name | `EnterpriseTools` | Used to form the Gateway URL environment variable. |
| Memory | DynamoDB table provisioned by CDK | Partitioned by AgentCore `session_id`; only the last four turns are loaded per request. |

## Repository contents

- `app/agent/` — AgentCore Runtime app, Python dependencies, and focused tests.
- `agentcore/` — AgentCore CLI project manifest and CDK app for Runtime session memory.
- `gateway/` — MCP tool schema and SAM template/Lambda implementation.
- `ARCHITECTURE.md` — Architecture and data-flow note.
