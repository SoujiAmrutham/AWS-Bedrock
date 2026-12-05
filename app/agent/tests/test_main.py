import logging

import pytest

import main


def test_validate_request_returns_trimmed_values():
    assert main.validate_request({"prompt": "  hello  ", "session_id": " session-1 "}) == (
        "hello",
        "session-1",
    )


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (None, TypeError),
        ({}, ValueError),
        ({"prompt": "hello"}, ValueError),
        ({"prompt": " ", "session_id": "s1"}, ValueError),
        ({"prompt": "hello", "session_id": ""}, ValueError),
        ({"prompt": "x" * 4001, "session_id": "s1"}, ValueError),
    ],
)
def test_validate_request_rejects_invalid_payload(payload, error):
    with pytest.raises(error):
        main.validate_request(payload)


def test_format_history_ignores_malformed_entries():
    assert (
        main.format_history(
            [
                {"role": "user", "content": "first"},
                {"role": "system", "content": "ignored"},
                {"role": "assistant", "content": "second"},
                {"role": "user", "content": 123},
            ]
        )
        == "user: first\nassistant: second"
    )


def test_load_history_returns_items_in_conversation_order(monkeypatch):
    class FakeTable:
        def query(self, **kwargs):
            assert kwargs["ScanIndexForward"] is False
            return {
                "Items": [
                    {"role": "assistant", "content": "reply"},
                    {"role": "user", "content": "hi"},
                ]
            }

    monkeypatch.setattr(main, "_memory_table", lambda: FakeTable())
    assert main.format_history(main.load_history("session-1")) == ("user: hi\nassistant: reply")


def test_save_exchange_writes_user_and_assistant_turns(monkeypatch):
    class FakeTable:
        def __init__(self):
            self.items = []

        def put_item(self, *, Item):
            self.items.append(Item)

    table = FakeTable()
    monkeypatch.setattr(main, "_memory_table", lambda: table)
    main.save_exchange("session-1", "question", "answer")

    assert [item["role"] for item in table.items] == ["user", "assistant"]
    assert [item["content"] for item in table.items] == ["question", "answer"]
    assert all(item["session_id"] == "session-1" for item in table.items)
    assert all(isinstance(item["expires_at"], int) for item in table.items)


def test_run_specialist_logs_completion_without_request_content(caplog):
    caplog.set_level(logging.INFO, logger="multi_agent")

    class FakeAgent:
        def __call__(self, request):
            return f"handled {request}"

    assert main._run_specialist(FakeAgent(), "private request", "customer_support") == (
        "handled private request"
    )
    assert '"event": "specialist_completed"' in caplog.text
    assert '"specialist": "customer_support"' in caplog.text
    assert "private request" not in caplog.text
