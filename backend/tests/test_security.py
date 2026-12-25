from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import security
from app.core.config import get_settings
from app.main import create_app
from tests_shared import signed_in

HEALTH = "/api/v1/health/live"


def test_security_headers(client):
    headers = client.get(HEALTH).headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "camera=()" in headers["Permissions-Policy"]
    assert "Strict-Transport-Security" not in headers
    assert "Content-Security-Policy" not in client.get("/docs").headers


def test_https_mode_adds_hsts(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "cookie_secure", True)
    assert "Strict-Transport-Security" in client.get(HEALTH).headers


def test_request_rate_is_limited(make_client, monkeypatch):
    monkeypatch.setattr(security.api_requests, "limit", 3)
    client = make_client()
    codes = [client.get("/api/v1/auth/me").status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]
    assert client.get(HEALTH).status_code == 200  # health checks are never blocked


def test_new_accounts_are_limited(make_client, monkeypatch):
    monkeypatch.setattr(security.registrations, "limit", 2)
    client = make_client()
    body = {"password": "correct-horse-battery"}
    codes = [client.post("/api/v1/auth/register", json=body | {"email": f"u{i}@example.com"}).status_code
             for i in range(3)]
    assert codes == [201, 201, 429]


def test_oversized_and_unsized_bodies_are_refused(client):
    big = client.post("/api/v1/auth/login", content=b"x" * 200_001)
    assert big.status_code == 413 and big.json()["error"]["code"] == "request_too_large"
    chunked = client.post("/api/v1/auth/login", content=iter([b"{}"]))
    assert chunked.status_code == 411


def test_expired_sessions_are_cleared_at_login(make_client, db_engine):
    client = signed_in(make_client)
    with db_engine.begin() as connection:
        connection.execute(text("UPDATE sessions SET expires_at = :t"), {"t": datetime(2020, 1, 1, tzinfo=timezone.utc)})
    client.post("/api/v1/auth/login", json={"email": "asha@example.com", "password": "correct-horse-battery"})
    with db_engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM sessions")).scalar() == 1


def test_built_web_page_is_served_without_hiding_the_api(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>Career</title>")
    (tmp_path.parent / "secret.txt").write_text("secret")
    monkeypatch.setattr(get_settings(), "frontend_dir", tmp_path)
    client = TestClient(create_app())
    assert "Career" in client.get("/").text
    assert client.get(HEALTH).json() == {"status": "ok"}
    missing = client.get("/api/v1/nothing")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
    assert client.get("/%2e%2e/secret.txt").status_code == 404
