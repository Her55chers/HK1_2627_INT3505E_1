import datetime as dt

import jwt
import pytest

import app as app_module
from app import create_app


@pytest.fixture()
def client():
    return create_app().test_client()


def login(client, email="an@example.com", password="Password123!"):
    return client.post("/auth/login", json={"email": email, "password": password})


def auth(client, **kw):
    return {"Authorization": "Bearer " + login(client, **kw).get_json()["access_token"]}


# Lớp 1: Talisman
def test_security_headers(client):
    h = login(client).headers
    assert "Strict-Transport-Security" not in h          # HSTS chỉ gửi qua HTTPS
    assert h["X-Frame-Options"] == "DENY"
    h = client.post("/auth/login", json={"email": "an@example.com", "password": "Password123!"},
                    headers={"X-Forwarded-Proto": "https"}).headers
    assert "max-age=31536000" in h["Strict-Transport-Security"]
    assert h["X-Frame-Options"] == "DENY"
    assert h["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in h["Content-Security-Policy"]
    assert h["Cache-Control"] == "no-store"


# Lớp 2: rate limit
def test_login_rate_limit_per_ip(client):
    codes = [login(client, password="wrong-pass").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_create_post_rate_limit_per_user(client):
    h1, h2 = auth(client), auth(client, email="binh@example.com", password="Password456!")
    body = {"title": "t", "body": "b"}
    assert [client.post("/posts", json=body, headers=h1).status_code for _ in range(4)] == [201] * 3 + [429]
    assert client.post("/posts", json=body, headers=h2).status_code == 201   # user khác không bị ảnh hưởng


# Lớp 3: validation
@pytest.mark.parametrize("body", [
    {"title": "", "body": "b"},
    {"title": "t"},
    {"title": "t", "body": "b", "visibility": "secret"},
    {"title": "t", "body": "b", "author_id": "u2"},          # mass assignment
])
def test_invalid_post_body(client, body):
    res = client.post("/posts", json=body, headers=auth(client))
    assert res.status_code == 400 and res.get_json()["error"] == "validation_error"


def test_body_too_large(client):
    res = client.post("/posts", json={"title": "t", "body": "x" * 20000}, headers=auth(client))
    assert res.status_code == 413


def test_login_invalid_email(client):
    assert login(client, email="not-an-email").status_code == 400


# Lớp 4: auth + authz
def test_no_token_401(client):
    assert client.get("/posts/1").status_code == 401


def test_expired_and_forged_token_401(client):
    now = dt.datetime.now(dt.timezone.utc)
    base = {"sub": "u1", "iss": app_module.JWT_ISS, "aud": app_module.JWT_AUD}
    expired = jwt.encode({**base, "exp": now - dt.timedelta(minutes=1)}, app_module.JWT_SECRET, "HS256")
    forged = jwt.encode({**base, "exp": now + dt.timedelta(minutes=5)}, "attacker-secret-attacker-secret!", "HS256")
    for tok in (expired, forged):
        assert client.get("/posts/1", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_bola_private_post_is_404(client):
    assert client.get("/posts/1", headers=auth(client)).status_code == 404
    owner = auth(client, email="binh@example.com", password="Password456!")
    assert client.get("/posts/1", headers=owner).status_code == 200


def test_crud_owner_only(client):
    h = auth(client)
    pid = client.post("/posts", json={"title": "t", "body": "b"}, headers=h).get_json()["id"]
    other = auth(client, email="binh@example.com", password="Password456!")
    assert client.patch(f"/posts/{pid}", json={"title": "x"}, headers=other).status_code == 404
    assert client.patch(f"/posts/{pid}", json={"title": "x"}, headers=h).get_json()["title"] == "x"
    assert client.delete(f"/posts/{pid}", headers=other).status_code == 404
    assert client.delete(f"/posts/{pid}", headers=h).status_code == 204
