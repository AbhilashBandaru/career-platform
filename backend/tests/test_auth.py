from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.auth.security import AttemptLimiter, verify_password

AUTH = "/api/v1/auth"
PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "a-different-long-one"


def register(client, email="asha@example.com", password=PASSWORD):
    return client.post(f"{AUTH}/register", json={"email": email, "password": password})


def login(client, email="asha@example.com", password=PASSWORD):
    return client.post(f"{AUTH}/login", json={"email": email, "password": password})


def csrf(response):
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def code(response):
    return response.json()["error"]["code"]


def scalar(engine, sql):
    with engine.connect() as connection:
        return connection.execute(text(sql)).scalar()


def test_register_signs_in_and_stores_only_hashes(make_client, db_engine):
    client = make_client()
    response = register(client, "Asha@Example.com")
    assert response.status_code == 201
    assert response.json()["user"]["email"] == "asha@example.com"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get(f"{AUTH}/me").status_code == 200
    stored = scalar(db_engine, "SELECT password_hash FROM users")
    assert stored.startswith("$argon2id$") and PASSWORD not in stored
    assert scalar(db_engine, "SELECT token_hash FROM sessions") != client.cookies["session"]


def test_duplicate_email_in_any_case(make_client):
    register(make_client())
    response = register(make_client(), "ASHA@example.com")
    assert response.status_code == 409 and code(response) == "email_taken"


@pytest.mark.parametrize("body", [
    {}, {"email": "asha@example.com"}, {"password": PASSWORD},
    {"email": "not-an-email", "password": PASSWORD},
    {"email": "asha@example.com", "password": "x" * 9},
    {"email": "asha@example.com", "password": "x" * 129},
    {"email": 5, "password": PASSWORD},
    {"email": "asha@example.com", "password": 1234567890},
])
def test_invalid_registration(make_client, body):
    response = make_client().post(f"{AUTH}/register", json=body)
    assert response.status_code == 422 and code(response) == "validation_error"


@pytest.mark.parametrize("length", [10, 128])
def test_password_length_limits_are_accepted(make_client, length):
    assert register(make_client(), password="x" * length).status_code == 201


def test_wrong_password_and_unknown_email_look_the_same(make_client):
    register(make_client())
    wrong = login(make_client(), password="wrong-password")
    unknown = login(make_client(), email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_login_is_limited_after_five_failures(make_client):
    register(make_client())
    client = make_client()
    for _ in range(5):
        assert login(client, password="wrong-password").status_code == 401
    assert login(client).status_code == 429


def test_signed_out_requests_are_refused(make_client):
    client = make_client()
    for path in ("me", "export"):
        assert client.get(f"{AUTH}/{path}").status_code == 401
    assert client.post(f"{AUTH}/logout").status_code == 401
    client.cookies.set("session", "made-up-token")
    assert client.get(f"{AUTH}/me").status_code == 401


def test_changes_need_the_csrf_token(make_client):
    client = make_client()
    register(client)
    assert code(client.post(f"{AUTH}/logout")) == "bad_csrf_token"
    assert code(client.post(f"{AUTH}/logout", headers={"X-CSRF-Token": "wrong"})) == "bad_csrf_token"


def test_other_websites_are_refused(make_client):
    client = make_client()
    response = client.post(f"{AUTH}/register", headers={"Origin": "http://evil.example"},
                           json={"email": "asha@example.com", "password": PASSWORD})
    assert response.status_code == 403 and code(response) == "bad_origin"


def test_logout_ends_the_session_for_a_copied_cookie_too(make_client):
    client = make_client()
    response = register(client)
    stolen = client.cookies["session"]
    assert client.post(f"{AUTH}/logout", headers=csrf(response)).status_code == 204
    other = make_client()
    other.cookies.set("session", stolen)
    assert other.get(f"{AUTH}/me").status_code == 401


def test_expired_session_is_refused(make_client, db_engine):
    client = make_client()
    register(client)
    with db_engine.begin() as connection:
        connection.execute(text("UPDATE sessions SET expires_at = :t"),
                           {"t": datetime.now(timezone.utc) - timedelta(seconds=1)})
    assert client.get(f"{AUTH}/me").status_code == 401


def test_change_password(make_client):
    first, second = make_client(), make_client()
    response = register(first)
    login(second)
    body = {"current_password": "wrong-password", "new_password": NEW_PASSWORD}
    assert first.post(f"{AUTH}/password", json=body, headers=csrf(response)).status_code == 403
    body["current_password"] = PASSWORD
    assert first.post(f"{AUTH}/password", json=body, headers=csrf(response)).status_code == 204
    assert first.get(f"{AUTH}/me").status_code == 200    # this browser stays signed in
    assert second.get(f"{AUTH}/me").status_code == 401   # others are signed out
    assert login(make_client()).status_code == 401
    assert login(make_client(), password=NEW_PASSWORD).status_code == 200


def test_export_holds_only_the_owners_data(make_client):
    asha, ravi = make_client(), make_client()
    register(asha)
    register(ravi, "ravi@example.com")
    response = asha.get(f"{AUTH}/export")
    assert response.json()["account"]["email"] == "asha@example.com"
    assert len(response.json()["sessions"]) == 1
    assert "ravi" not in response.text and "hash" not in response.text


def test_delete_account_removes_only_that_user(make_client, db_engine):
    asha, ravi = make_client(), make_client()
    response = register(asha)
    register(ravi, "ravi@example.com")
    wrong = asha.request("DELETE", f"{AUTH}/me", json={"password": "wrong-password"}, headers=csrf(response))
    assert wrong.status_code == 403
    done = asha.request("DELETE", f"{AUTH}/me", json={"password": PASSWORD}, headers=csrf(response))
    assert done.status_code == 204
    assert asha.get(f"{AUTH}/me").status_code == 401
    assert ravi.get(f"{AUTH}/me").status_code == 200
    for table in ("users", "sessions", "audit_events"):
        assert scalar(db_engine, f"SELECT count(*) FROM {table}") >= 1
    assert scalar(db_engine, "SELECT count(*) FROM users") == 1
    assert scalar(db_engine, "SELECT count(*) FROM sessions") == 1


def test_limiter_forgets_old_attempts():
    now = [0.0]
    limiter = AttemptLimiter(limit=2, window=10, clock=lambda: now[0])
    assert limiter.try_acquire("k") and limiter.try_acquire("k")
    assert not limiter.try_acquire("k")
    now[0] = 11
    assert limiter.try_acquire("k")


def test_damaged_hash_does_not_crash():
    assert verify_password("not-a-hash", "x") is False
