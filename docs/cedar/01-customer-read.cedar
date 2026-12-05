permit(
  principal == AgentCore::IamEntity::"arn:aws:sts::111122223333:assumed-role/REPLACE_WITH_READ_ROLE",
  action == AgentCore::Action::"EnterpriseSupportTools___get_customer_record",
  resource == AgentCore::Gateway::"arn:aws:bedrock-agentcore:us-west-2:111122223333:gateway/REPLACE_WITH_GATEWAY_ID"
)
when {
  context.input.customer_id like "CUST-*"
};
