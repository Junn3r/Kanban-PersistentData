import json
import os
from typing import Any

import httpx

OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"


class OpenRouterConfigurationError(Exception):
    pass


class OpenRouterRequestError(Exception):
    pass


def get_openrouter_api_key() -> str:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise OpenRouterConfigurationError("OPENROUTER_API_KEY is not configured.")
    return api_key


def openrouter_headers() -> dict[str, str]:
    api_key = get_openrouter_api_key()
    headers: dict[str, str] = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    site_url = os.environ.get("OPENROUTER_SITE_URL", "").strip()
    if site_url:
        headers["HTTP-Referer"] = site_url
    app_name = os.environ.get("OPENROUTER_APP_NAME", "").strip()
    if app_name:
        headers["X-Title"] = app_name
    return headers


def post_openrouter_chat(
    payload: dict[str, Any],
    *,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=60)

    try:
        response = client.post(
            OPENROUTER_CHAT_COMPLETIONS_URL,
            headers=openrouter_headers(),
            json=payload,
        )
        data = response.json()
        response.raise_for_status()
        if isinstance(data, dict) and "error" in data and not data.get("choices"):
            preview = json.dumps(data["error"], ensure_ascii=False)
            if len(preview) > 800:
                preview = f"{preview[:800]}…"
            raise OpenRouterRequestError(f"OpenRouter returned an error payload. {preview}")
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        body_preview = error.response.text.strip()
        if len(body_preview) > 800:
            body_preview = f"{body_preview[:800]}…"
        detail = f"OpenRouter returned HTTP {status}."
        if body_preview:
            detail = f"{detail} {body_preview}"
        raise OpenRouterRequestError(detail) from error
    except httpx.HTTPError as error:
        raise OpenRouterRequestError("OpenRouter request failed.") from error
    finally:
        if owns_client:
            client.close()

    return data


def fallback_assistant_text(message: dict[str, Any]) -> str:
    """Some OpenRouter models return content=null but put text in reasoning fields."""
    chunks: list[str] = []

    reasoning = message.get("reasoning")
    if isinstance(reasoning, str) and reasoning.strip():
        chunks.append(reasoning.strip())

    details = message.get("reasoning_details")
    if isinstance(details, list):
        for item in details:
            if not isinstance(item, dict):
                continue
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())

    # Dedupe while keeping order (reasoning often repeats reasoning_details[0].text)
    seen: set[str] = set()
    ordered: list[str] = []
    for part in chunks:
        if part not in seen:
            seen.add(part)
            ordered.append(part)

    return "\n".join(ordered)


def normalize_assistant_content(content: Any) -> str:
    if content is None:
        return ""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for chunk in content:
            if isinstance(chunk, dict):
                if chunk.get("type") == "text" and isinstance(chunk.get("text"), str):
                    parts.append(chunk["text"])
                elif isinstance(chunk.get("text"), str):
                    parts.append(chunk["text"])
            elif isinstance(chunk, str):
                parts.append(chunk)
        return "".join(parts).strip()

    if isinstance(content, dict):
        if isinstance(content.get("text"), str):
            return content["text"].strip()
        try:
            return json.dumps(content, ensure_ascii=False)
        except (TypeError, ValueError):
            raise OpenRouterRequestError(
                "OpenRouter message content object could not be serialized."
            ) from None

    raise OpenRouterRequestError("OpenRouter message content had an unexpected shape.")


def extract_message_content(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        preview = json.dumps(data, ensure_ascii=False)
        if len(preview) > 1200:
            preview = f"{preview[:1200]}…"
        raise OpenRouterRequestError(f"OpenRouter response had no choices. {preview}")

    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        preview = json.dumps(data, ensure_ascii=False)
        if len(preview) > 1200:
            preview = f"{preview[:1200]}…"
        raise OpenRouterRequestError(f"OpenRouter response missing message. {preview}")

    content = message.get("content")

    try:
        normalized = normalize_assistant_content(content)
    except OpenRouterRequestError as error:
        keys = sorted(message.keys())
        raise OpenRouterRequestError(
            f"OpenRouter assistant message could not be normalized. keys={keys}. {error}"
        ) from error

    if not normalized:
        refusal = message.get("refusal")
        if isinstance(refusal, str) and refusal.strip():
            raise OpenRouterRequestError(f"OpenRouter refused the request: {refusal.strip()}")

        fallback = fallback_assistant_text(message)
        if fallback:
            return fallback

        preview = json.dumps(message, ensure_ascii=False)
        if len(preview) > 1200:
            preview = f"{preview[:1200]}…"
        raise OpenRouterRequestError(f"OpenRouter response was empty. {preview}")

    return normalized


def ask_openrouter(
    prompt: str,
    *,
    client: httpx.Client | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "temperature": 0,
        "max_tokens": 32,
    }
    data = post_openrouter_chat(payload, client=client)
    return extract_message_content(data)


def complete_openrouter_json_schema(
    *,
    messages: list[dict[str, str]],
    schema: dict[str, Any],
    max_tokens: int,
    client: httpx.Client | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "kanban_ai_response",
                "strict": True,
                "schema": schema,
            },
        },
    }

    data = post_openrouter_chat(payload, client=client)
    return extract_message_content(data)


def complete_openrouter_plain_json(
    *,
    messages: list[dict[str, str]],
    max_tokens: int,
    client: httpx.Client | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    data = post_openrouter_chat(payload, client=client)
    return extract_message_content(data)


def complete_openrouter_plain_text_json(
    *,
    messages: list[dict[str, str]],
    max_tokens: int,
    client: httpx.Client | None = None,
) -> str:
    payload: dict[str, Any] = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    data = post_openrouter_chat(payload, client=client)
    return extract_message_content(data)


def parse_json_object(content: str) -> dict[str, Any]:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.removeprefix("```json").removeprefix("```").strip()
        if stripped.endswith("```"):
            stripped = stripped[: stripped.rfind("```")].strip()

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise OpenRouterRequestError("OpenRouter returned invalid JSON.") from None
        try:
            parsed = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError as error:
            raise OpenRouterRequestError("OpenRouter returned invalid JSON.") from error

    if not isinstance(parsed, dict):
        raise OpenRouterRequestError("OpenRouter JSON must be an object.")

    return parsed


def run_connectivity_check() -> str:
    return ask_openrouter("What is 2+2? Answer with only the number.")
