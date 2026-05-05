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

    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=30)

    try:
        response = client.post(
            OPENROUTER_CHAT_COMPLETIONS_URL,
            headers=headers,
            json=payload,
        )
        data = response.json()
        response.raise_for_status()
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

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise OpenRouterRequestError("OpenRouter response was invalid.") from error

    if not isinstance(content, str) or not content.strip():
        raise OpenRouterRequestError("OpenRouter response was empty.")

    return content.strip()


def run_connectivity_check() -> str:
    return ask_openrouter("What is 2+2? Answer with only the number.")
