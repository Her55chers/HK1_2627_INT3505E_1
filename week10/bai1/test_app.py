import pytest

from app import create_app


@pytest.fixture()
def client():
    return create_app().test_client()


def test_health(client):
    assert client.get("/livez").status_code == 200
    assert client.get("/readyz").get_json()["status"] == "ready"


def test_version(client):
    assert "git_sha" in client.get("/version").get_json()


def test_create_and_get_order(client):
    res = client.post("/api/orders", json={"item": "book", "qty": 2})
    assert res.status_code == 201
    assert res.headers["Location"] == "/api/orders/1"
    assert client.get("/api/orders/1").get_json()["item"] == "book"


@pytest.mark.parametrize("body", [None, {}, {"item": "x"}, {"item": "x", "qty": 0}, {"item": 1, "qty": 1}])
def test_invalid_order(client, body):
    assert client.post("/api/orders", json=body).status_code == 400


def test_not_found(client):
    assert client.get("/api/orders/99").status_code == 404
