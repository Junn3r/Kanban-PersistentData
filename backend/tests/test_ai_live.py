import os

import pytest
from fastapi.testclient import TestClient

from app.ai import OPENROUTER_MODEL
from app.main import app


def test_ai_connectivity_live_2_plus_2() -> None:
    """
    This test intentionally does a real network call to OpenRouter.
    It is skipped unless explicitly enabled to avoid accidental costs in CI.
    """

    if os.environ.get("PM_RUN_LIVE_AI_TESTS", "").strip().lower() not in {"1", "true"}:
        pytest.skip("Set PM_RUN_LIVE_AI_TESTS=1 to run the live OpenRouter test.")

    if not os.environ.get("OPENROUTER_API_KEY", "").strip():
        pytest.skip("OPENROUTER_API_KEY is required for the live OpenRouter test.")

    with TestClient(app) as client:
        response = client.get("/api/ai/connectivity")

    assert response.status_code == 200
    payload = response.json()
    assert payload["model"] == OPENROUTER_MODEL
    assert payload["answer"].strip() == "4"
