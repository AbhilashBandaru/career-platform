import pytest

from app import health


def fake_checks(monkeypatch, db_ok, ai_ok):
    monkeypatch.setattr(health, "check_database", lambda: (db_ok, "db"))
    monkeypatch.setattr(health, "check_ai_model", lambda: (ai_ok, "ai"))


@pytest.mark.parametrize("db_ok,ai_ok,code,status", [
    (True, True, 200, "ok"),
    (True, False, 200, "degraded"),
    (False, True, 503, "down"),
    (False, False, 503, "down"),
])
def test_health_states(client, monkeypatch, db_ok, ai_ok, code, status):
    fake_checks(monkeypatch, db_ok, ai_ok)
    response = client.get("/api/v1/health")
    assert response.status_code == code
    assert response.json()["status"] == status


def test_live_and_security_headers(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Request-ID"]


def test_unknown_path_uses_error_format(client):
    response = client.get("/api/v1/nothing")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_wrong_method_is_rejected(client):
    assert client.post("/api/v1/health").status_code == 405


def test_foreign_host_is_rejected(client):
    response = client.get("/api/v1/health/live", headers={"Host": "evil.example"})
    assert response.status_code == 400


def test_unexpected_error_hides_details(client, monkeypatch):
    def explode():
        raise RuntimeError("secret detail")

    monkeypatch.setattr(health, "check_database", explode)
    response = client.get("/api/v1/health")
    assert response.status_code == 500
    assert "secret detail" not in response.text
    assert response.json()["error"]["code"] == "internal_error"
