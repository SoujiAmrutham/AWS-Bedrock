# Enterprise Agent Deployment Architecture Review

**Status:** Proposed architecture; not a production deployment.
**Decision date:** 2026-12-05
**Scope:** Customer-support agent based on the sample in this repository. The current lab configuration is intentionally simpler: its tool Gateway uses `NONE` authorization and its specialists share one Runtime. Do not treat it as production-hardened.

## ADR-001 — Governed, region-bound Bedrock agent platform

**Decision.** Use AgentCore Runtime for isolated agent sessions, Amazon Bedrock for inference, AgentCore Gateway for every enterprise tool call, and an AgentCore Policy engine in `ENFORCE` mode. Keep the system in an approved AWS geography and require explicit approval for any cross-Region processing or replication.

```text
Enterprise app / identity provider
  └─ IAM or validated JWT ─> AgentCore Runtime (private VPC)
                               ├─ Claude via Bedrock
                               ├─ session context store (regional, encrypted)
                               └─ SigV4 / verified identity ─> AgentCore Gateway
                                                              ├─ Cedar policy engine
                                                              └─ least-privilege tool role
                                                                  └─ private Lambda/API/data
Runtime, Gateway, policy decisions and application telemetry ─> CloudWatch / CloudTrail
```

| Decision area | Production choice |
|---|---|
| **Model** | Pin Claude Haiku 4.5 (`us.anthropic.claude-haiku-4-5-20251001-v1:0`) for routine requests; promote to a larger model only when evaluation justifies latency/cost. Version the model, prompts, tool schemas, and guardrails. |
| **Region** | Use `us-west-2` as the home Region for Runtime, Gateway, tools, memory, keys, logs, and backups. The `us.` inference profile is US-geography scoped, not single-Region. For a strict Oregon-only rule, use a supported regional route; prohibit global inference and cross-geography replication absent approval. |
| **IAM** | Separate CI/OIDC, Runtime, Gateway, tool, and break-glass roles. Scope model invocation, memory table access, tool invocation, and tool data access independently. Add `aws:SourceAccount`/`aws:SourceArn` trust conditions; review synthesized policies and remove broad defaults before production. |
| **VPC** | Use Runtime ENIs in private subnets across two supported AZs; restrict security-group egress. Prefer AgentCore, Bedrock, CloudWatch, data, and image-service VPC endpoints; use Gateway managed private connectivity for private targets. Require approved subnets/groups with AgentCore IAM condition keys. Send required internet egress through approved NAT/firewall/proxy and Flow Logs. |
| **Residency** | Keep durable data, KMS keys, logs, and backups in the approved geography; use TLS, customer-managed KMS where required, redacted telemetry, least-privilege log access, explicit retention, and TTL. Check service-specific AgentCore cross-Region processing before enabling Policy, Memory, or Evaluation features. |
| **Cost** | Cap input/history, output tokens, tool calls, retries, session lifetime, and user rate. Use microVMs and Haiku for bursty routine work; set Budgets/Anomaly Detection, token/cost alarms, and log retention/sampling. Start with on-demand data capacity and avoid unnecessary NAT processing. |

**Consequences.** Gateway and Cedar become mandatory for data-changing/read-sensitive tools; direct invocation of data services by agent code is prohibited. The sample must move from `NONE` Gateway authorization to IAM or a fully validated JWT authorizer, attach an enforcing Policy engine, bind sessions to authenticated users, and separate read/write principals (or use verified workload identity) before it can satisfy this decision. A `session_id` supplied in JSON is not an identity claim.

## Threat model and policy matrix

**Assets:** customer records, notification capability, prompts/responses, session memory, model and tool credentials, policy configuration, and audit evidence. **Trust boundaries:** caller-to-Runtime authentication; Runtime-to-Gateway identity; Gateway-to-tool role; tool-to-data/network; telemetry and retained memory. Treat prompts and model output as untrusted. Prompt instructions are not authorization.

Attach the Policy engine to the `EnterpriseTools` Gateway in `ENFORCE` mode. AgentCore Policy is default-deny and `forbid` wins. The policies below are Cedar templates in [`docs/cedar/`](cedar/README.md); replace the example account, gateway ARN, and role ARNs after deployment, then validate against the Gateway-generated tool schema with `FAIL_ON_ANY_FINDINGS`.

| Policy | Threat controlled | Decision |
|---|---|---|
| `01-customer-read.cedar` | Unauthorized or malformed customer lookup | Permit only the designated read-agent IAM role to call `get_customer_record` on the specific Gateway, and only for IDs matching the approved customer namespace. |
| `02-notification-permit.cedar` | Unapproved write capability or malformed notification | Permit only the designated notification-agent IAM role to call `send_notification` on the specific Gateway with a namespace-valid customer ID and non-empty message. |
| `03-notification-forbid.cedar` | Another agent/service role gaining write access through a later permit | Explicitly forbid `send_notification` for every other IAM principal. Because `forbid` wins, a broader permit cannot override this separation. |

**Required negative tests:** an unrelated role cannot read; the read role cannot notify; invalid customer IDs and empty messages are denied; adding a new tool does not silently grant access. The current sample has both specialists inside one Runtime and therefore one execution role; it cannot provide this principal separation as-is. Split the sensitive specialist into a separately authorized Runtime, or use a supported, verified per-agent workload identity and validate the resulting principal at Gateway.

**Rollout:** create the Gateway and targets; create/attach the engine; deploy once to obtain the Gateway ARN; replace policy placeholders; add policies; validate; deploy in `ENFORCE`; test every allow and deny case. Keep the current demo Gateway’s `NONE` mode only for isolated lab use. See [policy setup](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-getting-started.html) and [Cedar examples](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-authoring-guide.html).

## Incident response runbook

1. **Detect and page.** Alert on elevated Runtime/Gateway errors or throttles, latency above SLO, policy-deny spikes, unexpected tool volume, model/token spend above budget, and sensitive-data alarms. Correlate AgentCore traces/CloudWatch logs with CloudTrail caller and control-plane events by request ID. Keep payload capture/redaction settings consistent with data policy.
2. **Triage and preserve evidence.** Declare severity and owner; record affected Runtime version, model/profile, prompt/tool schema, Gateway target, policy-engine version, Region, time window, and request IDs. Preserve relevant CloudTrail, policy-decision, Runtime, Gateway, Lambda, and VPC Flow Logs under incident retention. Do not paste customer content into tickets or public repositories.
3. **Contain first.** For unsafe tool behavior, add an explicit Cedar `forbid` or disable/remove the affected Gateway target and revoke its invocation permission. For a compromised Runtime, restrict invocation at the IAM/resource-policy boundary and suspend its endpoint. For notification abuse, revoke the tool role’s SNS publish permission or disable the topic subscription. Revoke/rotate compromised credentials and isolate unexpected egress.
4. **Roll back safely.** Route traffic to the last known-good immutable Runtime version/endpoint and restore the prior approved model, prompt, tool schema, and policy bundle through the deployment pipeline. Do not roll back by weakening authorization or deleting memory/audit data. Use idempotency keys and reconcile external side effects (for example, duplicate notification publishes) before replaying requests.
5. **Verify and close.** Re-run smoke, authorization-negative, data-isolation, and quality tests; send a small canary; confirm error/latency/cost/policy metrics recover. Notify data owners/security, preserve the timeline and root cause, track corrective actions, and only re-enable the tool after policy and evaluation sign-off.

**Break-glass order:** deny high-risk action → contain identity/target → preserve evidence → restore last known-good version → validate with canary → resume. Require two-person approval for restoring write tools.

## Evaluation and release gates

| When | Measure | Pass/fail gate |
|---|---|---|
| Every pull request | Unit/schema checks, Cedar validation, tool contract tests, dependency and IaC scans; versioned offline dataset for task success, correct tool choice/arguments, groundedness, and prompt-injection regressions | No critical/high security findings; all schema and policy tests pass; ≥95% overall task success and ≥99% on designated critical tasks; 100% of unauthorized-action tests denied; zero cross-session data leakage or critical sensitive-data exposure. |
| Nightly and before each model/prompt/tool release | Replay representative and adversarial cases; compare candidate with production baseline; measure p50/p95 latency, error/throttle rate, token use, cost per successful task, refusal quality, and policy decisions | p95 within the approved SLO (initial target <20 s); no material regression in task/policy metrics; cost per successful task within approved budget and no >15% regression without sign-off. |
| Pre-production canary, then each production rollout | Route 5% of traffic at the upstream router (or use a dedicated canary client) for at least 30 minutes; inspect live traces, alarms, deny/allow probes, and sampled outputs | No unauthorized action or data-leak finding; error rate <1%; p95 within SLO; spend within forecast. Any failed gate stops rollout and invokes rollback. |

Maintain a signed/versioned evaluation dataset, policy tests, and approved thresholds with the release artifact. A human reviewer must approve changes to model, system prompt, Gateway tool schema, Cedar policy, or identity mapping.

## References

- [AgentCore Runtime security best practices](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-security-best-practices.html)
- [AgentCore VPC connectivity](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-vpc.html)
- [AgentCore VPC IAM condition keys](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/security-vpc-condition.html)
- [AgentCore Policy and Cedar](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html)
- [AgentCore observability configuration](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html)
- [Bedrock cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)
- [AgentCore cross-Region inference](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/cross-region-inference.html)
