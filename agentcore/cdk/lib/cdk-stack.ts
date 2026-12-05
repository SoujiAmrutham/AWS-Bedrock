import {
  AgentCoreApplication,
  type AgentCoreApplicationProps,
} from "@aws/agentcore-cdk";
import { Stack, type StackProps, RemovalPolicy, aws_dynamodb as dynamodb } from "aws-cdk-lib";
import { Construct } from "constructs";

export interface AgentCoreStackProps extends StackProps {
  application: AgentCoreApplicationProps;
}

export class AgentCoreStack extends Stack {
  constructor(scope: Construct, id: string, props: AgentCoreStackProps) {
    super(scope, id, props);
    const application = new AgentCoreApplication(
      this,
      "Application",
      props.application,
    );

    if (!application.runtimes.has("orchestrator")) return;
    const runtime = application.runtime("orchestrator");
    const conversationMemory = new dynamodb.Table(this, "ConversationMemory", {
      partitionKey: {
        name: "session_id",
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: "event_id",
        type: dynamodb.AttributeType.STRING,
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      timeToLiveAttribute: "expires_at",
      removalPolicy: RemovalPolicy.DESTROY,
    });

    conversationMemory.grantReadWriteData(runtime);
    runtime.addEnvironmentVariable("MEMORY_TABLE_NAME", conversationMemory.tableName);
  }
}
