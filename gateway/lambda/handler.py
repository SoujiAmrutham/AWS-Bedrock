"""Gateway Lambda tools for fictional customer support operations."""

import json
import logging
import os
import re
import uuid

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

CUSTOMERS = {
    "CUST-1001": {
        "customer_id": "CUST-1001",
        "name": "Alex Morgan",
        "tier": "Gold",
        "preferred_channel": "email",
    },
    "CUST-1002": {
        "customer_id": "CUST-1002",
        "name": "Jamie Lee",
        "tier": "Standard",
        "preferred_channel": "sms",
    },
}


def _tool_name(context) -> str:
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    full_name = custom.get("bedrockAgentCoreToolName", "")
    return full_name.split("___", 1)[-1]


def _lookup_customer(event: dict) -> dict:
    customer_id = event.get("customer_id")
    if not isinstance(customer_id, str) or not re.fullmatch(r"CUST-\d{4}", customer_id):
        return {"error": "Provide a valid customer_id such as CUST-1001."}
    record = CUSTOMERS.get(customer_id)
    if record is None:
        return {"error": "No customer record found."}
    return {"customer": record}


def _send_notification(event: dict) -> dict:
    customer_id = event.get("customer_id")
    message = event.get("message")
    if not isinstance(customer_id, str) or customer_id not in CUSTOMERS:
        return {"error": "A known customer_id is required."}
    if not isinstance(message, str) or not message.strip() or len(message) > 500:
        return {"error": "message must contain 1 to 500 characters."}

    topic_arn = os.environ.get("NOTIFICATIONS_TOPIC_ARN")
    if not topic_arn:
        raise RuntimeError("NOTIFICATIONS_TOPIC_ARN is not configured.")
    notification_id = str(uuid.uuid4())
    boto3.client("sns").publish(
        TopicArn=topic_arn,
        Subject=f"Customer notification {notification_id}",
        Message=json.dumps(
            {
                "notification_id": notification_id,
                "customer_id": customer_id,
                "message": message.strip(),
            }
        ),
    )
    logger.info(
        json.dumps(
            {
                "event": "notification_published",
                "notification_id": notification_id,
                "customer_id": customer_id,
            }
        )
    )
    return {"status": "published", "notification_id": notification_id}


def lambda_handler(event, context):
    """Dispatch an AgentCore Gateway Lambda target invocation."""
    if not isinstance(event, dict):
        return {"error": "Tool input must be a JSON object."}
    name = _tool_name(context)
    if name == "get_customer_record":
        return _lookup_customer(event)
    if name == "send_notification":
        return _send_notification(event)
    logger.warning("Unknown Gateway tool requested: %s", name or "<missing>")
    return {"error": "Unknown tool."}
