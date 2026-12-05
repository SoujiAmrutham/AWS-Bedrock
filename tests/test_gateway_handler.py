import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway" / "lambda"))

from handler import _lookup_customer, lambda_handler


def test_lookup_customer_returns_fictional_record():
    result = _lookup_customer({"customer_id": "CUST-1001"})
    assert result["customer"]["tier"] == "Gold"


def test_lookup_customer_rejects_unknown_and_invalid_ids():
    assert "error" in _lookup_customer({"customer_id": "CUST-9999"})
    assert "error" in _lookup_customer({"customer_id": "../../"})


def test_handler_dispatches_gateway_tool_name():
    context = SimpleNamespace(
        client_context=SimpleNamespace(
            custom={
                "bedrockAgentCoreToolName": "EnterpriseSupportTools___get_customer_record"
            }
        )
    )
    result = lambda_handler({"customer_id": "CUST-1002"}, context)
    assert result["customer"]["preferred_channel"] == "sms"
