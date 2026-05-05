import os
from typing import Any

import httpx

OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "openai/gpt-oss-120b"


class OpenRouterConfigurationError(Exception):
    pass


class OpenRouterRequestError(Exception):
    pass


def get_openrouter_api_key() -> str:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise OpenRouterConfigurationError("OPENROUTER_API_KEY is not configured.")
    return api_key


def ask_openrouter(
    prompt: str,
    *,
    client: httpx.Client | None = None,
) -> str:
    api_key = get_openrouter_api_key()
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
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=30)

    try:
        response = client.post(
            OPENROUTER_CHAT_COMPLETIONS_URL,
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as error:
        raise OpenRouterRequestError("OpenRouter request failed.") from error
    finally:
        if owns_client:
            client.close()

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise OpenRouterRequestError("OpenRouter response was invalid.") from error

    if not isinstance(content, str) or not content.strip():
        raise OpenRouterRequestError("OpenRouter response was empty.")

    return content.strip()


def run_connectivity_check() -> str:
    return ask_openrouter("What is 2+2? Answer with only the number.")
