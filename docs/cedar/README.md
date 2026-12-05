# Cedar policy templates

These are reviewed starting points for the `EnterpriseTools` MCP Gateway in this repository, not deployed policies. They intentionally contain example account, principal, and Gateway identifiers. Replace them with the exact deployed values and the actual IAM principal IDs observed at Gateway. Do not deploy the examples unchanged.

The sample currently creates one Runtime role for both specialists and uses `NONE` Gateway authorization. The production design in [`../enterprise-architecture-review.md`](../enterprise-architecture-review.md) requires IAM-authenticated Gateway calls and separate read/notification principals (or a validated per-agent workload identity). Cedar cannot distinguish two in-process specialists that share the same IAM principal.

## Attach and validate

Use the AgentCore CLI from the project root. For production, create the Gateway with `AWS_IAM`, attach the engine in enforce mode, and use an MCP client that signs Gateway requests with SigV4.

These commands assume a fresh project. If the lab `EnterpriseTools` Gateway already exists with `NONE` authorization, do not add a duplicate or assume its authorizer can be changed in place. Create a separate production Gateway, update the tool target/action names and Runtime configuration to match, then validate the new policy set.

```powershell
agentcore add gateway --name EnterpriseTools --authorizer-type AWS_IAM
agentcore add policy-engine --name EnterpriseToolPolicy --attach-to-gateways EnterpriseTools --attach-mode enforce
```

Deploy the Gateway first so you can obtain its actual ARN. Replace:

- `arn:aws:bedrock-agentcore:us-west-2:111122223333:gateway/REPLACE_WITH_GATEWAY_ID`
- `arn:aws:sts::111122223333:assumed-role/REPLACE_WITH_READ_ROLE`
- `arn:aws:sts::111122223333:assumed-role/REPLACE_WITH_NOTIFICATION_ROLE`

Then add each policy and redeploy:

```powershell
agentcore add policy --name CustomerRead --engine EnterpriseToolPolicy --statement file://docs/cedar/01-customer-read.cedar --validation-mode FAIL_ON_ANY_FINDINGS
agentcore add policy --name NotificationPermit --engine EnterpriseToolPolicy --statement file://docs/cedar/02-notification-permit.cedar --validation-mode FAIL_ON_ANY_FINDINGS
agentcore add policy --name NotificationPrincipalBoundary --engine EnterpriseToolPolicy --statement file://docs/cedar/03-notification-forbid.cedar --validation-mode FAIL_ON_ANY_FINDINGS
agentcore deploy --region $env:AWS_REGION
```

Review the generated Cedar schema and validation findings; do not switch to `IGNORE_ALL_FINDINGS` to force deployment. Verify the policy engine reports `ENFORCE`, then test positive and negative cases in a non-production account. Policy decisions are not a replacement for least-privilege IAM on the Gateway and tool roles.
