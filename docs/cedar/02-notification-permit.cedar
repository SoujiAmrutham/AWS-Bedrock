permit(
  principal == AgentCore::IamEntity::"arn:aws:sts::111122223333:assumed-role/REPLACE_WITH_NOTIFICATION_ROLE",
  action == AgentCore::Action::"EnterpriseSupportTools___send_notification",
  resource == AgentCore::Gateway::"arn:aws:bedrock-agentcore:us-west-2:111122223333:gateway/REPLACE_WITH_GATEWAY_ID"
)
when {
  context.input.customer_id like "CUST-*" &&
  context.input.message != ""
};
