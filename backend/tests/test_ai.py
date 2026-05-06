import httpx
import pytest

from app.ai import (
    OPENROUTER_CHAT_COMPLETIONS_URL,
    OPENROUTER_MODEL,
    OpenRouterConfigurationError,
    ask_openrouter,
    extract_message_content,
    parse_json_object,
)


def test_openrouter_key_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    with pytest.raises(OpenRouterConfigurationError):
        ask_openrouter("What is 2+2?")


def test_openrouter_request_uses_expected_model_and_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "4",
                        }
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        answer = ask_openrouter("What is 2+2?", client=client)

    assert answer == "4"
    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == OPENROUTER_CHAT_COMPLETIONS_URL
    assert request.headers["authorization"] == "Bearer test-key"
    assert request.headers["content-type"] == "application/json"
    assert request.read()
    payload = request.content.decode()
    assert OPENROUTER_MODEL in payload
    assert "What is 2+2?" in payload


def test_extract_message_content_falls_back_to_reasoning_when_content_null() -> None:
    data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "refusal": None,
                    "reasoning": "Need to move card-1.",
                    "reasoning_details": [
                        {
                            "type": "reasoning.text",
                            "text": "Need to move card-1.",
                            "format": "unknown",
                            "index": 0,
                        }
                    ],
                }
            }
        ]
    }

    assert extract_message_content(data) == "Need to move card-1."


def test_extract_message_content_supports_chunked_content() -> None:
    data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": '{"reply":"hi","board_update":null}'},
                    ],
                }
            }
        ]
    }

    assert extract_message_content(data) == '{"reply":"hi","board_update":null}'


def test_parse_json_object_strips_markdown_fence() -> None:
    payload = parse_json_object(
        '```json\n{"reply":"ok","board_update":null}\n```'
    )

    assert payload == {"reply": "ok", "board_update": None}
