from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import (
    create_session_token,
    hash_password,
    parse_session_token,
    verify_password,
)
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("PM_DATABASE_PATH", str(tmp_path / "pm.sqlite3"))
    monkeypatch.setenv("PM_SECRET_KEY", "test-secret-do-not-use-in-prod")
    with TestClient(app) as test_client:
        yield test_client


def test_hash_password_round_trip() -> None:
    hashed = hash_password("hunter2!password")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("hunter2!password", hashed)
    assert not verify_password("wrong", hashed)


def test_hash_password_rejects_empty() -> None:
    with pytest.raises(ValueError):
        hash_password("")


def test_verify_password_handles_malformed_hash() -> None:
    assert verify_password("anything", "not-a-real-hash") is False
    assert verify_password("anything", "") is False
    assert verify_password("anything", "pbkdf2_sha256$X$Y$Z") is False


def test_session_token_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PM_SECRET_KEY", "round-trip-secret")
    token = create_session_token(42, now=1_000_000)
    assert parse_session_token(token, now=1_000_001) == 42


def test_session_token_expired(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PM_SECRET_KEY", "round-trip-secret")
    token = create_session_token(7, now=1_000_000)
    # Token has a 14-day TTL, jump well past it.
    assert parse_session_token(token, now=1_000_000 + 60 * 60 * 24 * 365) is None


def test_session_token_tampered(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PM_SECRET_KEY", "round-trip-secret")
    token = create_session_token(7)
    user_part, expires_part, signature = token.split(".")
    bad = f"{user_part}.{expires_part}.{'0' * len(signature)}"
    assert parse_session_token(bad) is None


def test_register_creates_user_sets_cookie_and_seeds_board(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={"username": "alice", "password": "supersecret", "display_name": "Alice"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert body["display_name"] == "Alice"
    assert "id" in body
    assert "pm_session" in response.cookies

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "alice"

    boards = client.get("/api/boards")
    assert boards.status_code == 200
    summaries = boards.json()
    assert len(summaries) == 1
    assert summaries[0]["title"] == "My Board"


def test_register_normalizes_username(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={"username": "  Bob123 ", "password": "supersecret"},
    )
    assert response.status_code == 201
    assert response.json()["username"] == "bob123"


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={"username": "carol", "password": "short"},
    )
    assert response.status_code == 422


def test_register_rejects_bad_username(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={"username": "has spaces", "password": "supersecret"},
    )
    assert response.status_code == 422


def test_register_rejects_duplicate(client: TestClient) -> None:
    client.post(
        "/api/auth/register",
        json={"username": "dup", "password": "supersecret"},
    )
    response = client.post(
        "/api/auth/register",
        json={"username": "dup", "password": "supersecret"},
    )
    assert response.status_code == 409


def test_login_with_default_user(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "password"},
    )
    assert response.status_code == 200
    assert response.json()["username"] == "user"
    assert "pm_session" in response.cookies


def test_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "wrong"},
    )
    assert response.status_code == 401


def test_login_rejects_unknown_user(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "nobody", "password": "doesnt matter"},
    )
    assert response.status_code == 401


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_logout_clears_session(client: TestClient) -> None:
    client.post("/api/auth/login", json={"username": "user", "password": "password"})
    assert client.get("/api/auth/me").status_code == 200

    out = client.post("/api/auth/logout")
    assert out.status_code == 200

    # The Set-Cookie deleted the cookie, so subsequent requests are unauth'd.
    assert client.get("/api/auth/me").status_code == 401


def test_authorization_header_works_as_fallback(client: TestClient) -> None:
    login = client.post(
        "/api/auth/login",
        json={"username": "user", "password": "password"},
    )
    cookie_value = login.cookies.get("pm_session")
    assert cookie_value

    # Clear cookies, use bearer token instead.
    client.cookies.clear()
    response = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {cookie_value}"}
    )
    assert response.status_code == 200
