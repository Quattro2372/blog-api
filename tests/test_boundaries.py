import inspect

import pytest
from fastapi.routing import APIRoute


def test_async_routes(application):
    routes = [r for r in application.routes if isinstance(r, APIRoute)]
    assert routes and all(inspect.iscoroutinefunction(r.endpoint) for r in routes)


def test_events_without_redis(client):
    result = client.get("events")
    assert result.status_code == 200 and "event: offline" in result.text


@pytest.mark.parametrize(
    "path",
    [
        "articles/0",
        "articles/-1",
        "articles/9223372036854775808",
        "comments/0",
        "comments?author_id=0",
        "articles?category_id=-1",
        "articles?page=0",
        "articles?size=0",
        "comments?size=51",
        "comments?page=abc",
        "articles?author_id=1%20OR%201=1",
    ],
)
def test_bad_parameters(client, path):
    assert client.get(path).status_code == 422


def test_limit_and_user_text(client):
    credentials = {"login": "limits", "password": "12345678"}
    info = dict(first_name="Лев", last_name="Лис", **credentials)
    for changes in ({"login": "x'"}, {"password": "1234567"}, {"last_name": " "}, {"admin": True}):
        assert client.post("auth/register", json=info | changes).status_code == 422
    assert client.post("auth/register", json=info).status_code == 201
    token = client.post("auth/login", json=credentials).json()["access_token"]
    h = {"Authorization": "Bearer " + token}
    text = "Книга 'О городе' & <текст>"
    data = {"title": "я" * 180, "content": text, "category_id": 1, "status": "published"}
    for changes in ({"title": "я" * 181}, {"category_id": 2**64}, {"content": "x" * 50001}):
        assert client.post("articles", headers=h, json=data | changes).status_code == 422
    post = client.post("articles", headers=h, json=data).json()
    assert post["content"] == text
    for content in (" ", "x" * 2001):
        body = {"article_id": post["id"], "content": content}
        assert client.post("comments", headers=h, json=body).status_code == 422
    assert client.get("articles?size=50").status_code == 200
