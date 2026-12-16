from uuid import uuid4

import pytest

PASSWORD = "secret12345"
ARTICLE = {
    "title": "День в горах",
    "content": "Я в восторге! Это замечательная поездка.",
    "category_id": 1,
    "status": "published",
}


def bearer(token):
    return {"Authorization": "Bearer " + token}


def signup(c):
    data = {"login": "test_" + uuid4().hex, "password": PASSWORD}
    info = dict(first_name="Иван", last_name="Петров", **data)
    reg = c.post("auth/register", json=info)
    assert reg.status_code == 201 and "password" not in reg.text
    tokens = c.post("auth/login", json=data).json()
    return info, tokens


@pytest.fixture
def author(client):
    return bearer(signup(client)[1]["access_token"])


@pytest.fixture
def reader(client):
    return bearer(signup(client)[1]["access_token"])


def post(c, author, **changes):
    response = c.post("articles", headers=author, json=ARTICLE | changes)
    assert response.status_code == 201, response.text
    return response.json()


def test_auth(client):
    c = client
    info, tokens = signup(c)
    assert c.post("auth/register", json=info).status_code == 409
    same_login = info | {"login": f" {info['login'].upper()} "}
    assert c.post("auth/register", json=same_login).status_code == 409
    login = {"login": info["login"], "password": "incorrect"}
    assert c.post("auth/login", json=login).status_code == 401
    assert c.get("me", headers=bearer(tokens["refresh_token"])).status_code == 401
    assert c.get("me").status_code == 401
    refresh = {"refresh_token": tokens["refresh_token"]}
    new = c.post("auth/refresh", json=refresh)
    assert new.status_code == 200 and new.json() != tokens
    assert c.post("auth/refresh", json=refresh).status_code == 401
    h = bearer(new.json()["access_token"])
    assert c.get("me", headers=h).json()["login"] == info["login"]
    data = {"old_password": "incorrect", "new_password": "newpass123"}
    assert c.put("auth/password", headers=h, json=data).status_code == 403
    data["old_password"] = PASSWORD
    same = {"old_password": PASSWORD, "new_password": PASSWORD}
    assert c.put("auth/password", headers=h, json=same).status_code == 400
    assert c.put("auth/password", headers=h, json=data).status_code == 204
    assert c.get("me", headers=h).status_code == 401
    assert (
        c.post("auth/refresh", json={"refresh_token": new.json()["refresh_token"]}).status_code
        == 401
    )
    login["password"] = PASSWORD
    assert c.post("auth/login", json=login).status_code == 401
    login["password"] = data["new_password"]
    h = bearer(c.post("auth/login", json=login).json()["access_token"])
    assert c.get("me", headers=h).status_code == 200
