# Architecture note

This note describes the educational implementation. Production deployment decisions and policy templates are in the [Enterprise Agent Deployment Architecture Review](docs/enterprise-architecture-review.md).

## Components and trust boundaries

1. **AgentCore Runtime** is an IAM-authorized HTTP runtime in `us-west-2`. Its execution role invokes the selected Bedrock model, reads/writes the sample's DynamoDB table, and connects to the configured Gateway.
2. **Supervisor and specialists** are request-local Strands agents. The supervisor can delegate only to the customer and notification specialists; specialist tool access is restricted to their respective Gateway MCP tools.
3. **AgentCore Gateway** converts the Lambda target's JSON schemas into MCP tools. The sample uses `NONE` inbound Gateway authorization for ease of setup; this is a lab-only choice. The Lambda's permissions are separately scoped to the SNS topic for publishing.
4. **DynamoDB** stores user/assistant turns keyed by Runtime session ID with a 30-day TTL. The Runtime role is granted access to this table only. The handler loads a bounded history window and writes each completed exchange.
5. **Observability** uses structured Python logs written to the AgentCore Runtime CloudWatch log stream. The invocation event includes a generated request ID, session ID, status, and elapsed time. It omits prompts, model output, customer data, and notification content.

## Request sequence

1. An IAM-authenticated caller invokes the `orchestrator` Runtime with `prompt` and a stable `session_id`.
2. The Runtime validates the input, loads recent turns from DynamoDB, and opens an MCP connection to `EnterpriseTools`.
3. The Strands supervisor delegates the user request to the customer or notification specialist.
4. The selected specialist calls its Gateway tool. Gateway invokes the Lambda, which returns a fictional record or publishes a notification event to SNS.
5. Each completed specialist emits a structured completion log. The supervisor returns the response; the Runtime persists the exchange and emits an invocation completion log.

## Boundaries and limitations

- Customer records are local fictional examples in the Lambda; replace them with an authenticated enterprise data source before real use.
- SNS publishes to a newly created topic with no subscriptions. Configure and secure delivery separately if adapting this sample.
- Gateway `NONE` mode is not suitable for production. Use a configured JWT or IAM authorizer and test the resulting client authentication before exposure.
- DynamoDB session IDs are supplied in the invocation payload. Production deployments should bind memory keys to a verified caller principal and enforce retention, encryption, and access policies.
- The structured invocation log is the minimum end-to-end observability signal; no tracing backend or metrics exporter is configured.
